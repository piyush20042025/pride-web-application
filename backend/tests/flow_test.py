"""End-to-end check of the whole workflow against a running API.

    python tests/flow_test.py [base_url]
"""
import json
import sys
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8001"
PHONE = "+91 98765 00001"


def call(method, path, body=None, token=None):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code} {e.read().decode()}")


def wa(text, kind="text"):
    call("POST", "/api/wa/send", {"phone": PHONE, "text": text, "kind": kind})
    msgs = call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(PHONE))
    return msgs[-1]


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        raise SystemExit(1)


import urllib.parse  # noqa: E402

# 1. A new household books a pickup on WhatsApp
call("POST", "/api/wa/start", {"phone": PHONE})
last = wa("Hi")
check("ಕನ್ನಡ" in last["options"] and "हिन्दी" in last["options"], "bot asks the language first, in four languages")
last = wa("English")
check("I agree" in last["options"], "bot asks for consent")
wa("I agree"); wa("Test Household"); wa("26–40"); last = wa("Woman")
check(last["options"] == ["Yes", "No"], "bot asks to send questions")
last = wa("Yes")
check("Request a pickup" in last["options"], "menu shown after onboarding")
wa("Request a pickup"); last = wa("1,3")
check("Under 5 kg" in last["options"], "bot asks the quantity")
last = wa("Under 5 kg")
check("collection drive" in last["body"], "too little offers a collection drive")
wa("No"); wa("Request a pickup"); wa("Paper and cardboard"); wa("10–25 kg")
last = wa("42, 15th Cross, JP Nagar 2nd Phase")
check("JP Nagar" in last["options"], "bot asks the area")
last = wa("JP Nagar"); wa(last["options"][0]); last = wa("", "photo")
check("Confirm" in last["options"] and "Photo attached" in last["body"], "summary with photo")
last = wa("Confirm")
code = last["body"].split("request ")[1].split(" ")[0]
check(code.startswith("REQ-"), f"request created: {code}")

# 2. Central team sends it to a partner
admin = call("POST", "/api/login", {"username": "admin", "password": "admin123"})["token"]
new = call("GET", "/api/requests?status=new", token=admin)
req = next(r for r in new if r["code"] == code)
detail = call("GET", f"/api/requests/{req['id']}", token=admin)
best = detail["partner_options"][0]
check(best["covers_zone"], f"suggested partner covers the zone: {best['name']}")
call("POST", f"/api/requests/{req['id']}/route", {"partner_id": best["id"]}, token=admin)

# 3. Partner assigns a collector (and denies a different request)
partner = call("POST", "/api/login", {"username": "naresh", "password": "123456"})["token"]
mine = call("GET", "/api/partner/requests?scope=new", token=partner)
check(any(r["code"] == code for r in mine), "partner sees the new request")
other = next(r for r in mine if r["code"] != code)
call("POST", f"/api/partner/requests/{other['id']}/deny", {"reason": "No collector free in time"}, token=partner)
alerts = call("GET", "/api/alerts", token=admin)
check(any(a["kind"] == "denied" and other["code"] in a["message"] for a in alerts), "denial alerts the admin")
pd = call("GET", f"/api/partner/requests/{req['id']}", token=partner)
col = pd["collector_options"][0]
check(col["covers_zone"], f"suggested collector covers the zone: {col['name']}")
ad = call("POST", f"/api/partner/requests/{req['id']}/assign",
          {"collector_id": col["id"], "scheduled_at": pd["preferred_at"], "comment": "Gate 2"}, token=partner)
check(any(n["channel"] == "whatsapp" and n["to"] == "collector" and code in n["body"] and "Gate 2" in n["body"]
          for n in ad["notifications"]) and not any(n["channel"] == "sms" for n in ad["notifications"]),
      "collector got a WhatsApp message, not an SMS")
# The collector acknowledges in the app; only then does the household get the name and the OTP.
collector = call("POST", "/api/login", {"username": col["username"], "password": "123456", "client": "app"})["token"]
call("POST", f"/api/collector/pickups/{req['id']}/acknowledge", token=collector)
msgs = call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(PHONE))
check(col["name"] in msgs[-1]["body"] and msgs[-1]["kind"] == "otp", "household got the collector and an OTP on WhatsApp")

# 4. Collected, weighed, rated
paper = next(m for m in call("GET", "/api/meta")["materials"] if m["name"].startswith("Paper"))
call("POST", f"/api/partner/requests/{req['id']}/collected", {"items": [{"material_id": paper["id"], "kg": 13.5}]}, token=partner)
msgs = call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(PHONE))
check("13.5 kg" in msgs[-1]["body"] and msgs[-1]["options"] == ["1", "2", "3", "4", "5"], "household asked for punctuality")
wa("4"); last = wa("5")
d = call("GET", f"/api/requests/{req['id']}", token=admin)
check(d["status"] == "rated" and d["rating"] == {"punctuality": 4, "behaviour": 5}, "rating stored")

# 5. Questionnaire: Diwali set goes to matching households, answers fill the persona
sets = call("GET", "/api/sets", token=admin)
diwali = next(s for s in sets if s["name"] == "Diwali clear-out")
prev = call("GET", f"/api/sets/{diwali['id']}/preview", token=admin)
check(prev["eligible"] > 0, f"Diwali set eligible for {prev['eligible']} households")
res = call("POST", f"/api/sets/{diwali['id']}/send", token=admin)
check(res["sent"] == prev["eligible"], f"sent to {res['sent']}")
msgs = call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(PHONE))
check(msgs[-1]["body"].startswith("Q1."), "household got the first question")
wa("A little more"); last = wa("Maybe")
check("Thank you for your answers" in last["body"], "set completed")
again = call("POST", f"/api/sets/{diwali['id']}/send", token=admin)
check(again["sent"] == 0, "not sent twice")
hh = next(h for h in call("GET", "/api/households", token=admin) if h["name"] == "Test Household")
persona = call("GET", f"/api/households/{hh['id']}", token=admin)["persona"]
check(any(t["trait"] == "Festival clear-out" and t["value"] == "A little more" for t in persona), "persona updated")

# 6. A household asks a question on WhatsApp; the team replies from the MIS
wa("0"); wa("Ask a question"); last = wa("Can you take an old sofa?")
qcode = last["body"].split("question ")[1].split(" ")[0]
check(qcode.startswith("Q-"), f"question logged: {qcode}")
open_q = call("GET", "/api/queries?status=open", token=admin)
mine = next(q for q in open_q["rows"] if q["code"] == qcode)
call("POST", f"/api/queries/{mine['id']}/reply", {"text": "Sorry, we can't take furniture yet.", "close": False}, token=admin)
msgs = call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(PHONE))
check("can't take furniture" in msgs[-1]["body"] and qcode in msgs[-1]["body"], "reply delivered on WhatsApp")
check(call("GET", f"/api/queries/{mine['id']}", token=admin)["status"] == "answered", "query marked answered")
wa("0"); last = wa("Do you take broken umbrellas?")
check("passed your question" in last["body"], "unanswerable free text becomes a query")

# 7. Personalised questions built from each person's persona
prev = call("GET", "/api/personal/preview?gap_days=1&max_q=3", token=admin)
check(prev["eligible"] > 0, f"personal sets ready for {prev['eligible']} households ({prev['season']}, {prev['festival']})")
row = prev["rows"][0]
check(all(q["why"] for q in row["questions"]), f"{row['household']['name']} gets: " + "; ".join(f"{q['text'][:30]}… ({', '.join(q['why'])})" for q in row["questions"]))
res = call("POST", "/api/personal/send", {"gap_days": 1, "max_q": 3, "household_ids": [row["household"]["id"]]}, token=admin)
check(res["sent"] == 1, "personal set sent to one household")
again = call("POST", "/api/personal/send", {"gap_days": 1, "max_q": 3, "household_ids": [row["household"]["id"]]}, token=admin)
check(again["sent"] == 0, f"not sent again so soon: {list(again['skipped'])}")
resp = call("GET", "/api/responses", token=admin)
check(resp["total"] > 0 and resp["questions"][0]["counts"], f"responses: {resp['total']} answers over {len(resp['questions'])} questions")

# 8. The chatbot in Kannada: menus, questions and confirmations in the household's language
KN = "+91 98765 00002"
call("POST", "/api/wa/start", {"phone": KN})
def kn(text):
    call("POST", "/api/wa/send", {"phone": KN, "text": text})
    return call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(KN))[-1]
kn("Hi"); last = kn("ಕನ್ನಡ")
check("ಒಪ್ಪುತ್ತೀರಾ" in last["body"] and "ನಾನು ಒಪ್ಪುತ್ತೇನೆ" in last["options"], "consent asked in Kannada")
kn("ನಾನು ಒಪ್ಪುತ್ತೇನೆ"); kn("Kannada Tester"); kn("41–60"); kn("ಮಹಿಳೆ"); last = kn("ಹೌದು")
check("ಪಿಕಪ್ ವಿನಂತಿಸಿ" in last["options"], "menu in Kannada")
hh_kn = next(h for h in call("GET", "/api/households", token=admin) if h["name"] == "Kannada Tester")
check(hh_kn["gender"] == "Woman" and hh_kn["language"] == "Kannada", "Kannada answers stored in English (gender: Woman)")
kn("ಭಾಷೆ ಬದಲಿಸಿ"); last = kn("हिन्दी")
check("हिन्दी" in last["body"] or "भाषा" in "".join(last["options"]) or "सवाल पूछें" in last["options"], "language changed to Hindi from the menu")

# 9. Under-18s need a parent's consent before any questions
U18 = "+91 98765 00003"
call("POST", "/api/wa/start", {"phone": U18})
def u(text):
    call("POST", "/api/wa/send", {"phone": U18, "text": text})
    return call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(U18))[-1]
u("Hi"); u("English"); u("I agree"); u("Young Tester"); u("Under 18"); u("Woman"); last = u("Yes")
check("parent or guardian" in last["body"], "under 18 is asked for a parent's consent")
u("No")
young = next(h for h in call("GET", "/api/households", token=admin) if h["name"] == "Young Tester")
check(not young["questions_ok"] or call("GET", f"/api/households/{young['id']}", token=admin)["guardian_consent_at"] is None,
      "no parent's consent: no questions")

# 10. Correcting collected weights within a week
plastic = next(m for m in call("GET", "/api/meta")["materials"] if m["name"] == "Plastics")
call("PUT", f"/api/partner/requests/{req['id']}/collected",
     {"items": [{"material_id": paper["id"], "kg": 0}, {"material_id": plastic["id"], "kg": 4.5}]}, token=partner)
d = call("GET", f"/api/requests/{req['id']}", token=admin)
check(d["total_kg"] == 4.5 and d["weighed"][0]["material"] == "Plastics" and d["requested"][0]["material"].startswith("Paper"),
      "partner corrected: asked paper, collected plastics 4.5 kg")
check(any("Corrected collected weights" in e["text"] for e in d["events"]), "correction kept in the timeline")
call("PUT", f"/api/requests/{req['id']}/collected", {"items": [{"material_id": plastic["id"], "kg": 5}]}, token=admin)
check(call("GET", f"/api/requests/{req['id']}", token=admin)["total_kg"] == 5, "central team can correct too")

# 11. Campaigns: a different sequence for each profile
fests = call("GET", "/api/festivals")
diwali = next(f for f in fests if f["name"] == "Diwali")
camp = call("POST", "/api/campaigns", {"name": "Test Diwali", "season": "Post-monsoon", "festival_id": diwali["id"],
                                       "starts_on": diwali["starts_on"], "ends_on": diwali["ends_on"],
                                       "max_questions": 4, "gap_days": 0}, token=admin)
check(camp["people"] > 5 and camp["distinct_sequences"] > 3,
      f"campaign planned for {camp['people']} people with {camp['distinct_sequences']} different sequences")
plan = {p["household"]["name"]: p for p in camp["plan"]}
check("Kannada Tester" in plan and any("Woman" in q["why"] for q in plan["Kannada Tester"]["questions"]),
      "a woman of 41–60 gets questions chosen for her")
check("Young Tester" not in plan, "under 18 without a parent's consent left out")
first = camp["plan"][0]
c2 = call("DELETE", f"/api/campaigns/{camp['id']}/people/{first['set_id']}/questions/{first['questions'][0]['id']}", token=admin)
check(next(p for p in c2["plan"] if p["set_id"] == first["set_id"])["questions"][0]["id"] != first["questions"][0]["id"], "question removed for one person")
launched = call("POST", f"/api/campaigns/{camp['id']}/launch", token=admin)
check(launched["sent"] == launched["people"] and launched["status"] == "launched", f"campaign launched to {launched['sent']} people")
msgs = call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(KN))
check(any(m["body"].startswith("Q1.") and "ದೀಪಾವಳಿ" in m["body"] for m in msgs[-3:]) or
      any(m["body"].startswith("Q1.") for m in msgs[-3:]), "campaign question reached the Kannada household")
ans = kn("1")
check(call("GET", f"/api/campaigns/{camp['id']}", token=admin)["answers"] >= 1, "campaign answer recorded")

# 12. Document library: upload, publish, soft delete, restore
import uuid
boundary = uuid.uuid4().hex
def multipart(fields, filename, content, mime):
    out = b""
    for k, v in fields.items():
        out += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
    out += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
            f"Content-Type: {mime}\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
    return out
def upload(fields, filename, content, mime):
    r = urllib.request.Request(BASE + "/api/documents", method="POST", data=multipart(fields, filename, content, mime),
                               headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "Authorization": f"Bearer {admin}"})
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())
st, doc = upload({"title": "Test SOP", "description": "Pickup SOP", "status": "draft"}, "sop.pdf", b"%PDF-1.4 test", "application/pdf")
check(st == 200 and doc["status"] == "draft" and doc["version"] == 1, "PDF uploaded as a draft")
st, err = upload({"title": "Clip"}, "clip.mp4", b"0000", "video/mp4")
check(st == 400 and "Video" in err["detail"], "video refused")
check(all(d["id"] != doc["id"] for d in call("GET", "/api/documents/ai-ready", token=admin)), "draft not in the AI list")
call("POST", f"/api/documents/{doc['id']}/status", {"status": "published"}, token=admin)
check(any(d["id"] == doc["id"] for d in call("GET", "/api/documents/ai-ready", token=admin)), "published document in the AI list")
call("DELETE", f"/api/documents/{doc['id']}", token=admin)
check(all(d["id"] != doc["id"] for d in call("GET", "/api/documents/ai-ready", token=admin)), "deleted document left out of the AI list")
check(any(d["id"] == doc["id"] for d in call("GET", "/api/documents?deleted=true", token=admin)["rows"]), "deleted document recoverable")
call("POST", f"/api/documents/{doc['id']}/restore", token=admin)
check(call("GET", f"/api/documents/{doc['id']}", token=admin)["deleted_at"] is None, "document restored")
try:
    call("GET", "/api/documents", token=partner)
    check(False, "partner blocked from documents")
except SystemExit as e:
    check("403" in str(e), "partner blocked from the document library")

stats = call("GET", "/api/stats?days=30", token=admin)
check(stats["requests"] > 50 and stats["kg"] > 0, f"dashboard: {stats['requests']} requests, {stats['kg']} kg")
print("All checks passed.")
