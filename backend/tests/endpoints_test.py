"""Checks the JWT sign-in, master data, reports, exports, logs and WhatsApp webhook endpoints.

    python tests/endpoints_test.py [base_url]

Run against a local API (it signs test tokens with backend/.jwt_secret and the webhook
settings in backend/.env). It adds test zones, partners and users; reseed afterwards.
"""
import hashlib
import hmac
import json
import urllib.parse
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import jwt

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8001"
HERE = Path(__file__).resolve().parent.parent
ENV = dict(l.split("=", 1) for l in (HERE / ".env").read_text().splitlines() if "=" in l and not l.startswith("#"))
RUN = uuid.uuid4().hex[:5]
NUM = f"{int(RUN, 16) % 100000:05d}"  # phone numbers unique to this run
fails = 0


def call(method, path, body=None, token=None, raw=None, headers=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(BASE + path, method=method, data=data, headers={
        "Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {}), **(headers or {})})
    try:
        with urllib.request.urlopen(req) as r:
            text = r.read().decode("utf-8")
            ctype = r.headers.get("Content-Type", "")
            return r.status, (json.loads(text) if "json" in ctype else text), r.headers
    except urllib.error.HTTPError as e:
        text = e.read().decode()
        try:
            return e.code, json.loads(text), e.headers
        except ValueError:
            return e.code, text, e.headers


def check(cond, what):
    global fails
    print(("PASS " if cond else "FAIL ") + what)
    fails += not cond


def ok(method, path, body=None, token=None):
    code, data, _ = call(method, path, body, token)
    if code != 200:
        print(f"     {method} {path} -> {code} {data}")
    return code, data

# ---------------------------------------------------------------- JWT

code, a, _ = call("POST", "/api/login", {"username": "admin", "password": "admin123", "device": "test", "client": "mis"})
check(code == 200 and a["access_token"] and a["refresh_token"] and a["token"] == a["access_token"], "login gives access + refresh tokens (and 'token' for app v2.1)")
claims = jwt.decode(a["access_token"], options={"verify_signature": False})
check(claims["typ"] == "access" and claims["role"] == "superadmin" and claims["exp"] - claims["iat"] == a["expires_in"], "access token claims: type, role, expiry")
ADMIN = a["access_token"]
check(call("GET", "/api/me", token=ADMIN)[0] == 200, "access token works")
check(call("GET", "/api/me", token=a["refresh_token"])[0] == 401, "refresh token refused as an access token")
check(call("GET", "/api/me", token=ADMIN[:-3] + "abc")[0] == 401, "tampered token refused")
check(call("GET", "/api/me")[0] == 401, "no token refused")
secret = (HERE / ".jwt_secret").read_text().strip() if not ENV.get("JWT_SECRET") else ENV["JWT_SECRET"]
old = jwt.encode({"sub": claims["sub"], "sid": claims["sid"], "typ": "access", "iat": int(time.time()) - 7200,
                  "exp": int(time.time()) - 60}, secret, algorithm="HS256")
code, d, _ = call("GET", "/api/me", token=old)
check(code == 401 and "expired" in d["detail"], "expired access token refused with 'expired'")
code, r, _ = call("POST", "/api/auth/refresh", {"refresh_token": a["refresh_token"]})
check(code == 200 and call("GET", "/api/me", token=r["access_token"])[0] == 200, "refresh gives a working access token")
code, sessions = ok("GET", "/api/auth/sessions", token=ADMIN)
check(code == 200 and any(s["current"] for s in sessions), "my open sign-ins listed")
code, t2, _ = call("POST", "/api/login", {"username": "admin", "password": "admin123", "device": "test-2"})
check(ok("POST", "/api/auth/logout", token=t2["access_token"])[0] == 200, "sign out")
check(call("GET", "/api/me", token=t2["access_token"])[0] == 401, "access token dead after sign-out")
check(call("POST", "/api/auth/refresh", {"refresh_token": t2["refresh_token"]})[0] == 401, "refresh token dead after sign-out")
check(call("GET", "/api/me", token=ADMIN)[0] == 200, "other sign-ins unaffected")
P = call("POST", "/api/login", {"username": "naresh", "password": "123456"})[1]["access_token"]
check(call("GET", "/api/zones", token=P)[0] == 403, "partner refused on admin master data")

# ---------------------------------------------------------------- master data

code, z = ok("POST", "/api/zones", {"name": f"Test Zone {RUN}", "lat": 12.97, "lng": 77.59}, ADMIN)
check(code == 200 and z["no"] >= 6, "zone added")
check(call("POST", "/api/zones", {"name": f"Test Zone {RUN}", "lat": 12.97, "lng": 77.59}, ADMIN)[0] == 400, "duplicate zone refused")
check(call("POST", "/api/zones", {"name": "Mysuru", "lat": 12.3, "lng": 76.6}, ADMIN)[0] == 400, "zone outside Bengaluru refused")
check(ok("PUT", f"/api/zones/{z['id']}", {"name": f"Test Zone {RUN} B", "code": z["code"], "lat": 12.98, "lng": 77.6}, ADMIN)[1]["name"].endswith(" B"), "zone renamed")
code, m = ok("POST", "/api/materials", {"name": f"Tetra packs {RUN}", "paid": True, "rate_per_kg": 3}, ADMIN)
check(code == 200 and m["rate_per_kg"] == 3, "waste type added with a rate")
check(ok("PUT", f"/api/materials/{m['id']}", {"name": m["name"], "paid": True, "rate_per_kg": 4.5}, ADMIN)[1]["rate_per_kg"] == 4.5, "monthly rate changed")
check(call("PUT", f"/api/materials/{m['id']}", {"name": m["name"], "paid": True, "rate_per_kg": 0}, ADMIN)[0] == 400, "paid type with ₹0 refused")
audit = ok("GET", "/api/audit?q=Rate%20for", token=ADMIN)[1]
check(any("₹3 → ₹4.5" in r["text"] for r in audit["rows"]), "rate change in the audit trail")
code, p = ok("POST", "/api/partners", {"name": f"Test SHG {RUN}", "kind": "Self-help group", "phone": "97654" + NUM,
                                        "address": "1 Test Road", "zone_ids": [z["id"]], "material_ids": [m["id"]]}, ADMIN)
check(code == 200 and p["code"].startswith("PT-") and p["zones"][0]["id"] == z["id"], "partner added with zones and waste types")
check(call("POST", "/api/partners", {"name": "X", "kind": "Bank", "phone": "1", "address": "", "zone_ids": [], "material_ids": []}, ADMIN)[0] == 400, "bad partner refused")
code, c = ok("POST", "/api/collectors", {"partner_id": p["id"], "name": "Test Collector", "phone": "96543" + NUM,
                                          "address": "2 Test Road", "zone_id": z["id"]}, ADMIN)
check(code == 200 and c["code"].startswith("WC-"), "collector registered by the central team")
check(call("POST", "/api/collectors", {"partner_id": p["id"], "name": "Twin", "phone": "96543" + NUM, "address": "x road", "zone_id": z["id"]}, ADMIN)[0] == 400, "duplicate collector phone refused")
body = {"name": "Test Collector", "phone": "96543" + NUM, "address": "2 Test Road", "zone_id": z["id"], "active": False}
check(ok("PUT", f"/api/collectors/{c['id']}", body, ADMIN)[0] == 200, "collector switched off")
mine = call("GET", "/api/partner/collectors", token=P)[1][0]
check(call("PUT", f"/api/partner/collectors/{c['id']}", body, P)[0] == 404, "partner can't edit another partner's collector")
busy = [x for x in call("GET", "/api/partner/collectors", token=P)[1] if x["upcoming"]]
if busy:
    b = busy[0]
    code, d, _ = call("PUT", f"/api/partner/collectors/{b['id']}", {"name": b["name"], "phone": b["phone"], "address": b["address"],
                                                                     "zone_id": b["zone_id"], "active": False}, P)
    check(code == 400 and "coming up" in d["detail"], "collector with upcoming pickups can't be switched off")
code, d = ok("PUT", f"/api/partner/collectors/{mine['id']}", {"name": mine["name"], "phone": mine["phone"], "address": mine["address"] + " ",
                                                             "zone_id": mine["zone_id"], "zone2_id": mine["zone2_id"]}, P)
check(code == 200, "partner edits own collector")

code, u = ok("POST", "/api/users", {"username": f"coord{RUN}", "password": "secret1", "name": "Test Coordinator",
                                     "role": "partner", "partner_id": p["id"]}, ADMIN)
check(code == 200 and u["active"], "partner coordinator account added")
code, ut = call("POST", "/api/login", {"username": f"coord{RUN}", "password": "secret1"})[:2]
check(code == 200, "new coordinator signs in")
check(ok("POST", f"/api/users/{u['id']}/password", {"password": "secret2"}, ADMIN)[0] == 200, "admin resets the password")
check(call("GET", "/api/me", token=ut["access_token"])[0] == 401, "reset signs the user out")
ut = call("POST", "/api/login", {"username": f"coord{RUN}", "password": "secret2"})[1]
edit = {"name": "Test Coordinator", "role": "partner", "partner_id": p["id"], "active": False}
check(ok("PUT", f"/api/users/{u['id']}", edit, ADMIN)[0] == 200, "account switched off")
check(call("GET", "/api/me", token=ut["access_token"])[0] == 401, "switched-off account's token refused")
check(call("POST", "/api/login", {"username": f"coord{RUN}", "password": "secret2"})[0] == 403, "switched-off account can't sign in")
me_id = call("GET", "/api/me", token=ADMIN)[1]["id"]
check(call("PUT", f"/api/users/{me_id}", {"name": "Asha", "role": "superadmin", "active": False}, ADMIN)[0] == 400, "admin can't switch themself off")
detail = ok("GET", f"/api/users/{me_id}", token=ADMIN)[1]
check(detail["sessions"] and detail["sign_ins"], "user detail lists sign-ins")
check(ok("GET", "/api/users", token=ADMIN)[0] == 200, "users listed")

code, h = ok("POST", "/api/help", {"title": f"Test article {RUN}", "points": ["One", " ", "Two"]}, ADMIN)
check(code == 200 and h["points"] == ["One", "Two"], "help article added, blank points dropped")
check(any(x.get("id") == h["id"] for x in call("GET", "/api/help")[1]), "help article shows in the partner app list")
check(ok("DELETE", f"/api/help/{h['id']}", token=ADMIN)[0] == 200, "help article removed")

hh = call("GET", "/api/households", token=ADMIN)[1][-1]
full = call("GET", f"/api/households/{hh['id']}", token=ADMIN)[1]
check(ok("PUT", f"/api/households/{hh['id']}", {"name": full["name"], "address": full["address"], "language": "Kannada",
                                                "age_band": full["age_band"], "gender": full["gender"]}, ADMIN)[0] == 200, "household profile corrected")
check(ok("GET", f"/api/households/{hh['id']}/messages", token=ADMIN)[0] == 200, "household WhatsApp conversation")
code, d, _ = call("POST", f"/api/households/{hh['id']}/erase", {"confirm": "nope"}, ADMIN)
check(code == 400, "erase needs the household code typed")

# ---------------------------------------------------------------- switched-off records stay switched off

code, nc = ok("POST", "/api/partner/collectors", {"name": "Off Collector", "phone": "93210" + NUM, "address": "5 Test Road", "zone_id": 4}, P)
ok("PUT", f"/api/partner/collectors/{nc['id']}", {"name": "Off Collector", "phone": "93210" + NUM, "address": "5 Test Road", "zone_id": 4, "active": False}, P)
waiting = call("GET", "/api/partner/requests?scope=new", token=P)[1]
if waiting:
    code, d, _ = call("POST", f"/api/partner/requests/{waiting[0]['id']}/assign",
                      {"collector_id": nc["id"], "scheduled_at": "2026-12-01T10:00:00", "comment": ""}, P)
    check(code == 400 and "switched off" in d["detail"], "switched-off collector can't be assigned")
code, coord, _ = call("POST", "/api/users", {"username": f"off{RUN}", "password": "secret1", "name": "Off Coordinator",
                                             "role": "partner", "partner_id": p["id"]}, ADMIN)
ct = call("POST", "/api/login", {"username": f"off{RUN}", "password": "secret1"})[1]["access_token"]
pbody = {"name": p["name"], "kind": "Self-help group", "phone": "97654" + NUM, "address": "1 Test Road",
         "zone_ids": [z["id"]], "material_ids": [m["id"]], "active": False}
check(ok("PUT", f"/api/partners/{p['id']}", pbody, ADMIN)[0] == 200, "partner switched off")
check(call("GET", "/api/me", token=ct)[0] == 401, "its coordinator's token stops working")
check(call("POST", "/api/login", {"username": f"off{RUN}", "password": "secret1"})[0] == 403, "its coordinator can't sign in again")
fresh = call("GET", "/api/requests?status=new", token=ADMIN)[1]
if fresh:
    code, d, _ = call("POST", f"/api/requests/{fresh[0]['id']}/route", {"partner_id": p["id"]}, ADMIN)
    check(code == 400 and "active partner" in d["detail"], "switched-off partner can't be sent requests")

# ---------------------------------------------------------------- reports and exports

for name in ("requests", "materials", "partners", "collectors", "zones", "turnaround", "ratings", "engagement"):
    code, rep = ok("GET", f"/api/reports/{name}?from=2026-10-01&to=2026-11-30&group=week", token=ADMIN)
    good = code == 200 and rep["dimensions"] and all(len(row) == len(rep["dimensions"]) for row in rep["source"])
    check(good, f"report {name}: {len(rep.get('source', []))} rows, ECharts dataset shape")
code, rep = ok("GET", "/api/reports/requests?from=2026-01-01&to=2026-12-31&group=month", token=ADMIN)
check(len(rep["source"]) == 12 and sum(r[1] for r in rep["source"]) > 0, "monthly requests: 12 periods")
check(call("GET", "/api/reports/requests?from=2026-11-10&to=2026-11-01", token=ADMIN)[0] == 400, "start after end refused")
mine = ok("GET", "/api/reports/collectors?from=2026-01-01", token=P)[1]
check({row[1] for row in mine["source"]} == {"JP Nagar Waste Pickers' Collective"}, "partner sees only their own collectors")
check(call("GET", "/api/reports/partners", token=P)[0] == 403, "partner refused on the all-partner report")
code, csvtext, hdr = call("GET", "/api/exports/requests.csv?from=2026-01-01", token=ADMIN)
check(code == 200 and csvtext.lstrip("﻿").startswith("code,created") and "attachment" in hdr["Content-Disposition"], "requests CSV export")
code, csvtext, _ = call("GET", "/api/exports/households.csv", token=ADMIN)
check(code == 200 and "••" in csvtext, "households CSV has masked phones")
check(call("GET", "/api/exports/passwords.csv", token=ADMIN)[0] == 404, "unknown export refused")
check(ok("GET", "/api/notifications?channel=whatsapp&size=5", token=ADMIN)[1]["total"] > 0, "notification log")

# ---------------------------------------------------------------- WhatsApp webhook

code, ch, _ = call("GET", f"/api/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token={ENV['WA_VERIFY_TOKEN']}&hub.challenge=42")
check(code == 200 and ch == "42", "webhook verification answers Meta's challenge")
check(call("GET", "/api/webhooks/whatsapp?hub.mode=subscribe&hub.verify_token=wrong&hub.challenge=42")[0] == 403, "wrong verify token refused")
phone = f"9198{int(RUN, 16) % 10**8:08d}"
payload = json.dumps({"entry": [{"changes": [{"value": {"messages": [{"from": phone, "type": "text", "text": {"body": "Hi"}}]}}]}]}).encode()
sig = "sha256=" + hmac.new(ENV["WA_APP_SECRET"].encode(), payload, hashlib.sha256).hexdigest()
check(call("POST", "/api/webhooks/whatsapp", raw=payload, headers={"X-Hub-Signature-256": "sha256=bad"})[0] == 403, "unsigned webhook refused")
code, d, _ = call("POST", "/api/webhooks/whatsapp", raw=payload, headers={"X-Hub-Signature-256": sig})
check(code == 200 and d["messages"] == 1, "signed webhook message accepted")
p10 = phone[-10:]
msgs = call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(f"+91 {p10[:5]} {p10[5:]}"))[1]
check(len(msgs) >= 2 and msgs[0]["direction"] == "in" and msgs[-1]["direction"] == "out", "the bot replied to the webhook message")

# Erase that new household's personal data (DPDP request)
new = next(x for x in call("GET", "/api/households", token=ADMIN)[1] if x["phone"].endswith(p10[-3:]) and x["requests"] == 0)
check(ok("POST", f"/api/households/{new['id']}/erase", {"confirm": new["code"]}, ADMIN)[0] == 200, "household erased")
after = call("GET", f"/api/households/{new['id']}", token=ADMIN)[1]
gone = call("GET", f"/api/households/{new['id']}/messages", token=ADMIN)[1]
check(after["name"] == "" and "erased" in after["phone"] and gone == [] and after["questions_opted_out"], "name, phone and chat removed; no more questions")

print(f"\n{'All checks passed.' if not fails else f'{fails} check(s) failed.'}")
sys.exit(1 if fails else 0)
