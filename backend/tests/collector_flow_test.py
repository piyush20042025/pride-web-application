"""Follows one pickup through all four kinds of user, and checks roles, notifications,
live tracking, the OTP and the activity log.

    python tests/collector_flow_test.py [base_url]

Run against a local API with the sample data. It uses a request that is still new.
"""
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8001"
fails = 0


def call(method, path, body=None, token=None, expect=200, client_ip=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json", "User-Agent": "pride-test"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if client_ip:
        headers["X-Forwarded-For"] = client_ip
    req = urllib.request.Request(BASE + path, method=method, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req) as r:
            status, text, ctype = r.status, r.read().decode("utf-8"), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        status, text, ctype = e.code, e.read().decode(), e.headers.get("Content-Type", "")
    out = json.loads(text) if "json" in ctype and text else text
    if expect and status != expect:
        check(False, f"{method} {path} gave {status}, expected {expect}: {str(out)[:200]}")
    return out


def check(ok, what):
    global fails
    fails += 0 if ok else 1
    print(("  ok    " if ok else "  FAIL  ") + what)


def login(username, password, client):
    out = call("POST", "/api/login", {"username": username, "password": password, "client": client, "device": "test"}, expect=0)
    return out.get("access_token") if isinstance(out, dict) else None, out


print("Roles and sign-in")
ADMIN, a = login("admin", "admin123", "mis")
check(a["user"]["role"] == "superadmin" and a["user"]["permissions"]["activity"] == "edit", "admin is the super admin with every module")
POWER, p = login("meera", "power123", "mis")
check(p["user"]["role"] == "power" and p["user"]["permissions"]["users"] == "none", "meera is a power user without user management")
AGENCY, _ = login("naresh", "123456", "app")
COLL, c = login("shravan", "123456", "app")
check(c["user"]["role"] == "collector" and c["user"]["collector"]["code"] == "WC-01", "shravan signs in as collector WC-01")
check(login("shravan", "123456", "mis")[0] is None, "a collector can't sign in to the web MIS")
check(login("admin", "admin123", "app")[0] is None, "the super admin can't sign in to the mobile app")
check(login("shravan", "wrong-password", "app")[0] is None, "a wrong password is refused")
call("GET", "/api/requests", token=POWER)
call("GET", "/api/users", token=POWER, expect=403)
call("GET", "/api/activity", token=POWER, expect=403)
call("GET", "/api/roles", token=POWER, expect=403)
call("POST", "/api/zones", {"no": 99, "code": "Z99", "name": "Nowhere", "lat": 12.9, "lng": 77.6}, token=POWER, expect=403)
call("GET", "/api/requests", token=COLL, expect=403)
call("GET", "/api/partner/requests", token=COLL, expect=403)
call("GET", "/api/collector/pickups", token=AGENCY, expect=403)
call("GET", "/api/reports/requests", token=COLL, expect=403)
check(True, "each role is kept to its own endpoints")

print("Central team sends a request to the agency")
new = call("GET", "/api/requests?status=new", token=POWER)
me_agency = call("GET", "/api/me", token=AGENCY)
if new:
    req = new[0]
    rid, code = req["id"], req["code"]
    d = call("POST", f"/api/requests/{rid}/route", {"partner_id": me_agency["partner"]["id"]}, token=POWER)
    check(d["step"] == "with_partner", f"{code} is with the agency")
    n = call("GET", "/api/me/notifications", token=AGENCY)
    check(any(code in x["title"] for x in n["rows"]) and n["unread"] > 0, "the agency gets an app notification")
else:  # nothing new: use a request that is already waiting with the agency
    waiting = call("GET", "/api/partner/requests?scope=new", token=AGENCY)
    if not waiting:
        sys.exit("No new request in the sample data to test with. Book one on the WhatsApp simulator first.")
    rid, code = waiting[0]["id"], waiting[0]["code"]
    print(f"  (no new request; using {code}, already with the agency)")

print("Agency assigns a collector")
pd = call("GET", f"/api/partner/requests/{rid}", token=AGENCY)
phone = pd["household"]["phone"]
shravan = next(x for x in pd["collector_options"] if x["code"] == "WC-01")
check(shravan["username"] == "shravan" and shravan["can_sign_in"], "the agency sees the collector's app sign-in")
when = (datetime.now() + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0).isoformat()
d = call("POST", f"/api/partner/requests/{rid}/assign", {"collector_id": shravan["id"], "scheduled_at": when, "comment": "Gate 2"}, token=AGENCY)
check(d["step"] == "assigned" and d["status"] == "assigned", "assigned, waiting for the collector")
check(all(x["channel"] != "sms" for x in d["notifications"]), "nothing is sent by SMS")
check(any(x["channel"] == "whatsapp" and x["to"] == "collector" for x in d["notifications"]), "the collector gets a WhatsApp message")

print("Collector")
n = call("GET", "/api/me/notifications", token=COLL)
check(any(x["title"] == f"New pickup {code}" for x in n["rows"]), "the collector gets an app notification")
mine = call("GET", "/api/collector/pickups?scope=new", token=COLL)
pk = next(x for x in mine if x["id"] == rid)
check(pk["address"] is None and pk["household"]["phone"] is None and pk["note"] == "Gate 2",
      "before acknowledging: area and note only, no address or phone")
call("POST", f"/api/collector/pickups/{rid}/start", {}, token=COLL, expect=400)
pk = call("POST", f"/api/collector/pickups/{rid}/acknowledge", token=COLL)
check(pk["step"] == "acknowledged" and pk["address"] and pk["household"]["phone"], "after \"I'll collect this\": full address and phone")
msgs = call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(phone))
otp_msg = [m for m in msgs if m["kind"] == "otp"][-1]["body"]
otp = re.findall(r"(?<![-\d])\d{4,6}(?!\d)", otp_msg)[-1]
check("OTP" in otp_msg and len(otp) == 4, "the household gets the collector's name and a 4-digit OTP on WhatsApp")
n = call("GET", "/api/me/notifications", token=AGENCY)
check(any("acknowledged" in x["title"] for x in n["rows"]), "the agency is told the collector acknowledged")
call("POST", f"/api/collector/pickups/{rid}/otp", {"code": otp}, token=COLL, expect=400)  # not at the door yet
pk = call("POST", f"/api/collector/pickups/{rid}/start", {"lat": 12.9063, "lng": 77.5857, "mode": "scooter", "planned_m": 3200, "planned_s": 540}, token=COLL)
check(pk["step"] == "on_the_way" and pk["trip"]["planned_m"] == 3200, "journey started")
for i in range(1, 6):
    call("POST", f"/api/collector/pickups/{rid}/location", {"lat": 12.9063 + i * 0.0012, "lng": 77.5857 + i * 0.0009, "accuracy": 8}, token=COLL)
lv = call("GET", "/api/live", token=POWER)
trip = next((t for t in lv["trips"] if t["id"] == rid), None)
check(trip is not None and len(trip["trip"]["trail"]) >= 5 and trip["trip"]["travelled_m"] > 500, "the live map shows the collector and the trail")
check(any(b["id"] == rid and b["step"] == "on_the_way" for b in lv["board"]), "the board shows the pickup as on the way")
msgs = call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(phone))
check(msgs[-1]["direction"] == "out" and "Shravan" in msgs[-1]["body"] and msgs[-1]["kind"] == "template",
      "the household is told the collector is on the way")
pk = call("POST", f"/api/collector/pickups/{rid}/arrived", {"lat": 12.9123, "lng": 77.5902}, token=COLL)
check(pk["step"] == "arrived", "arrived at the door")
call("POST", f"/api/collector/pickups/{rid}/collected", {"items": [{"material_id": 1, "kg": 5}]}, token=COLL, expect=400)
wrong = "0000" if otp != "0000" else "1111"
r = call("POST", f"/api/collector/pickups/{rid}/otp", {"code": wrong}, token=COLL)
check(r["ok"] is False and r["left"] == 4, "a wrong OTP is refused, 4 tries left")
r = call("POST", f"/api/collector/pickups/{rid}/otp", {"code": otp}, token=COLL)
check(r["ok"] is True and r["pickup"]["otp_ok"], "the right OTP opens the collection form")
mats = call("GET", "/api/meta")["materials"]
asked = pk["requested"][0]["material_id"]
extra = next(m["id"] for m in mats if m["id"] != asked)
pk = call("POST", f"/api/collector/pickups/{rid}/collected",
          {"items": [{"material_id": asked, "kg": 7.5}, {"material_id": extra, "kg": 2}], "lat": 12.9123, "lng": 77.5902}, token=COLL)
check(pk["step"] == "collected" and pk["total_kg"] == 9.5 and pk["address"] is None, "collected 9.5 kg; the address is hidden again")

print("MIS afterwards")
d = call("GET", f"/api/requests/{rid}", token=POWER)
check(d["step"] == "collected" and d["recorded_by"] == "collector" and d["trip"]["ended_at"], "the request shows collected, recorded by the collector")
check(not any(otp in x["body"] for x in d["notifications"] if "OTP" in x["body"]), "the OTP is hidden in the MIS message list")
hm = call("GET", f"/api/households/{d['household']['id']}/messages", token=POWER)
check(not any(otp in m["body"] for m in hm if m["kind"] == "otp"), "the OTP is hidden in the MIS conversation view")
n = call("GET", "/api/me/notifications", token=AGENCY)
check(any("collected" in x["title"] for x in n["rows"]), "the agency is told it was collected")
call("POST", "/api/me/notifications/read", {}, token=AGENCY)
check(call("GET", "/api/me/notifications", token=AGENCY)["unread"] == 0, "notifications can be marked read")

print("Roles and settings")
roles = call("GET", "/api/roles", token=ADMIN)
check(len(roles["roles"]) == 4 and roles["permissions"]["power"]["documents"] in ("none", "view", "edit"), "four roles with a permission table")
call("GET", "/api/documents", token=POWER, expect=403 if roles["permissions"]["power"]["documents"] == "none" else 200)
call("PUT", "/api/roles/power", {"documents": "view"}, token=ADMIN)
call("GET", "/api/documents", token=POWER)
call("PUT", "/api/roles/power", {"documents": roles["permissions"]["power"]["documents"]}, token=ADMIN)
call("PUT", "/api/roles/power", {"activity": "view"}, token=ADMIN, expect=400)
st = call("GET", "/api/settings", token=ADMIN)
check({s["name"] for s in st} >= {"otp_digits", "otp_tries", "ack_minutes", "track_seconds"}, "settings are listed")
call("PUT", "/api/settings", {"otp_tries": 99}, token=ADMIN, expect=400)
call("PUT", "/api/settings", {"otp_tries": 5}, token=POWER, expect=403)

print("Activity log")
act = call("GET", f"/api/activity?request_id={rid}&size=200", token=ADMIN, client_ip="203.0.113.7")
kinds = {x["kind"] for x in act["rows"]}
check({"Assignment", "Pickup", "OTP", "Collection", "WhatsApp sent", "Notification sent"} <= kinds, f"every step of {code} is logged")
check(not any(otp in x["detail"] for x in act["rows"] if "OTP" in x["detail"]), "no OTP is written to the log")
by = call("GET", "/api/activity?user=shravan&size=200", token=ADMIN)
check(by["rows"] and all(x["username"] == "shravan" and x["ip"] and (x["app"] == "Mobile app" or x["kind"] == "Sign-in failed")
                       for x in by["rows"]),
      "filter by user: shravan's entries, with app and IP address")
failed = call("GET", "/api/activity?kind=Sign-in%20failed&size=5", token=ADMIN)
check(failed["rows"] and failed["rows"][0]["username"] == "shravan", "failed sign-ins are logged with the user name tried")
today = datetime.now().date().isoformat()
check(call("GET", f"/api/activity?date_from={today}&date_to={today}", token=ADMIN)["total"] > 10, "filter by From and To")
check(call("GET", "/api/activity?date_to=2020-01-01", token=ADMIN)["total"] == 0, "nothing before the system existed")
call("PUT", "/api/roles/power", {"documents": "view"}, token=ADMIN, client_ip="203.0.113.7")
last = call("GET", "/api/activity?kind=Admin%20change&size=1", token=ADMIN)["rows"][0]
check(last["ip"] == "203.0.113.7" and "permissions" in last["detail"], "the caller's IP address is recorded")
call("PUT", "/api/roles/power", {"documents": roles["permissions"]["power"]["documents"]}, token=ADMIN)
csv_text = call("GET", "/api/activity.csv?user=shravan", token=ADMIN)
check(csv_text.startswith("﻿Date and time,User name") and "shravan" in csv_text, "CSV export")
check(call("GET", "/api/activity?kind=Export&size=1", token=ADMIN)["rows"], "the export is itself logged")

print(f"\n{'All checks passed.' if not fails else f'{fails} check(s) failed.'}")
sys.exit(1 if fails else 0)
