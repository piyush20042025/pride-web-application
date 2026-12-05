"""Books a few fresh pickups through the WhatsApp simulator, so there is something new to send,
assign and collect when trying the system.

    python tests/book_pickups.py [base_url] [how_many]

Each one is a new household that goes through language, consent, profile and booking, as a
person would on WhatsApp. With --send, each request is also sent to the agency that covers its zone.
"""
import json
import random
import sys
import urllib.parse
import urllib.request

args = [a for a in sys.argv[1:] if not a.startswith("--")]
BASE = args[0] if args else "http://127.0.0.1:8001"
COUNT = int(args[1]) if len(args) > 1 else 3
PEOPLE = [
    ("Asha Menon", "26–40", "Woman", "Paper and cardboard", "18, 9th Cross, JP Nagar 2nd Phase", "JP Nagar"),
    ("Rahul Verma", "41–60", "Man", "Plastics", "7, 3rd Main, JP Nagar 1st Phase", "JP Nagar"),
    ("Deepa Nair", "26–40", "Woman", "Old clothes and textiles", "22, 2nd Cross, Domlur Layout", "Domlur"),
    ("Imran Sheikh", "18–25", "Man", "Paper and cardboard", "5, 6th Main, Mahalakshmi Layout", "Mahalakshmi Layout"),
    ("Latha Gowda", "60+", "Woman", "Metals", "31, 14th Cross, JP Nagar 3rd Phase", "JP Nagar"),
]


def call(method, path, body=None, token=None):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def book(person) -> str:
    name, age, gender, waste, address, area = person
    phone = f"98{random.randint(10000000, 99999999)}"
    full = call("POST", "/api/wa/start", {"phone": phone})["phone"]

    def wa(text, kind="text"):
        call("POST", "/api/wa/send", {"phone": full, "text": text, "kind": kind})
        return call("GET", "/api/wa/messages?phone=" + urllib.parse.quote(full))[-1]

    for text in ("Hi", "English", "I agree", name, age, gender, "Yes", "Request a pickup", waste, "10–25 kg", address):
        last = wa(text)
    last = wa(area if area in last["options"] else last["options"][0])
    wa(last["options"][0])           # the first time slot offered
    wa("", "photo")
    last = wa("Confirm")
    return last["body"].split("request ")[1].split(" ")[0].rstrip(".")


codes = [book(p) for p in PEOPLE[:COUNT]]
print("Booked:", ", ".join(codes))
if "--send" in sys.argv:
    t = call("POST", "/api/login", {"username": "admin", "password": "admin123", "client": "mis"})["access_token"]
    for r in call("GET", "/api/requests?status=new", token=t):
        if r["code"] in codes:
            best = call("GET", f"/api/requests/{r['id']}", token=t)["partner_options"][0]
            call("POST", f"/api/requests/{r['id']}/route", {"partner_id": best["id"]}, token=t)
            print(f"  {r['code']} sent to {best['name']}")
