"""Lists every API endpoint from the FastAPI app: group, method, path, who may call it, what it does.

    cd prototype/backend && PYTHONPATH=. .venv/bin/python ../docs/api_catalogue.py ../docs/api_catalogue.json

Who may call it is read from each route's dependencies, so it always matches the code.
"""
import json
import sys

from fastapi.routing import APIRoute

from app import auth
from app.main import app

# Plain descriptions for endpoints written before routes carried summaries.
WHAT = {
    "GET /api/stats": "Dashboard numbers: requests, collected kg, turnaround, zones, ratings, WhatsApp use",
    "GET /api/events": "Latest activity across all requests",
    "GET /api/requests": "Pickup requests, filtered by status, zone, partner or search",
    "GET /api/requests/{rid}": "One request: household, items, routing, assignments, timeline, suggested partners",
    "POST /api/requests/{rid}/route": "Send a request to a partner",
    "POST /api/requests/{rid}/cancel": "Cancel a request with a reason; the household is told",
    "PUT /api/requests/{rid}/collected": "Correct collected weights (within 7 days)",
    "GET /api/alerts": "Denials, late, unacknowledged and stalled pickups, OTP lockouts, far-away collections, low ratings",
    "POST /api/alerts/{aid}/ack": "Mark an alert as seen",
    "GET /api/partners": "Partners with zones, waste types and performance",
    "GET /api/partners/{pid}": "One partner: collectors, coordinators, denials",
    "GET /api/collectors": "Collectors with pickups, kg and ratings",
    "GET /api/households": "Households, searchable (phones masked)",
    "GET /api/households/{hid}": "One household: persona, requests, answers, queries, campaigns",
    "GET /api/queries": "Questions households asked on WhatsApp, by status",
    "GET /api/queries/{qid}": "One query with replies and the household's persona",
    "POST /api/queries/{qid}/reply": "Reply on WhatsApp; optionally close",
    "POST /api/queries/{qid}/close": "Close a query without replying",
    "GET /api/faqs": "Approved answers to insert in a reply",
    "GET /api/questions": "Question bank with targeting and translations",
    "POST /api/questions": "Add a question (targeting and translations checked)",
    "PUT /api/questions/{qid}": "Edit a question",
    "GET /api/sets": "Question sets",
    "POST /api/sets": "Create a question set",
    "PUT /api/sets/{sid}": "Edit a question set",
    "GET /api/sets/{sid}/preview": "Who a set would reach",
    "POST /api/sets/{sid}/send": "Send a set on WhatsApp",
    "GET /api/festivals": "Festival and event calendar",
    "POST /api/festivals": "Add a festival or event",
    "DELETE /api/festivals/{fid}": "Remove a festival",
    "GET /api/personal/preview": "Personalised questions each household would get, from its persona",
    "POST /api/personal/send": "Send the personalised questions",
    "GET /api/personal/history": "Personalised sends so far",
    "GET /api/responses": "Answers, filtered by question, gender, age, season",
    "GET /api/campaigns": "Campaigns",
    "POST /api/campaigns": "Create a campaign for a season or festival",
    "GET /api/campaigns/{cid}": "One campaign: each person's planned questions, and who was left out and why",
    "PUT /api/campaigns/{cid}": "Edit a campaign",
    "POST /api/campaigns/{cid}/plan": "Re-plan each household's question sequence",
    "POST /api/campaigns/{cid}/launch": "Launch: questions go out at the set gap",
    "DELETE /api/campaigns/{cid}/people/{sid}": "Leave one person out",
    "DELETE /api/campaigns/{cid}/people/{sid}/questions/{qid}": "Drop one question from a person's sequence",
    "POST /api/campaigns/{cid}/people/{sid}/questions/{qid}/swap": "Swap a question for the next best one",
    "GET /api/documents": "Document library (draft, published, deleted)",
    "POST /api/documents": "Upload a document (no video or audio; 25 MB)",
    "GET /api/documents/ai-ready": "Published documents for the AI step",
    "GET /api/documents/{did}": "One document with versions and history",
    "PUT /api/documents/{did}": "Edit title and description",
    "POST /api/documents/{did}/file": "Upload a new version",
    "POST /api/documents/{did}/status": "Publish or return to draft",
    "DELETE /api/documents/{did}": "Delete (recoverable)",
    "POST /api/documents/{did}/restore": "Restore a deleted document",
    "GET /api/documents/{did}/download": "Download a version",
    "GET /api/partner/summary": "Home screen numbers for the agency",
    "GET /api/partner/requests": "My agency's requests: new, open, done",
    "GET /api/partner/requests/{rid}": "One request with the household's full phone and address",
    "POST /api/partner/requests/{rid}/deny": "Deny with a reason; the central team is alerted",
    "POST /api/partner/requests/{rid}/assign": "Assign a collector and time; the collector gets an app notification and WhatsApp",
    "POST /api/partner/requests/{rid}/collected": "Record weights per waste type (and a photo)",
    "PUT /api/partner/requests/{rid}/collected": "Correct weights within 7 days",
    "POST /api/partner/requests/{rid}/photo": "Upload the pickup photo (10 MB)",
    "POST /api/partner/requests/{rid}/missed": "Collector missed the visit; household and collector told on WhatsApp",
    "GET /api/partner/collectors": "My collectors with stats",
    "POST /api/partner/collectors": "Register a collector, with an app user name and password",
    "GET /api/partner/collectors/{cid}": "One collector with pickup history",
    "GET /api/wa/households": "Simulator: households to chat as",
    "POST /api/wa/start": "Simulator: start a chat from a phone number",
    "GET /api/wa/messages": "Simulator: a household's chat",
    "POST /api/wa/send": "Simulator: send a message as the household",
    "GET /api/meta": "Zones, waste types, partners, seasons, languages and other lists",
    "GET /api/help": "Help articles for the mobile app",
    "GET /api/health": "Is the API up",
    "GET /api/routing/{path:path}": "Passed to the routing service: service health and the Bengaluru map file",
    "POST /api/routing/{path:path}": "Passed to the routing service: shortest road route, distance matrix, GPS trail matching",
}
NEW = {  # added in November 2026 (master data, JWT, reports, exports, logs, webhook)
    "/api/auth/refresh", "/api/auth/logout", "/api/auth/sessions", "/api/zones", "/api/zones/{zid}", "/api/materials",
    "/api/materials/{mid}", "/api/partners", "/api/partners/{pid}", "/api/collectors", "/api/collectors/{cid}",
    "/api/partner/collectors/{cid}", "/api/users", "/api/users/{uid}", "/api/users/{uid}/password",
    "/api/users/{uid}/sign-out", "/api/help", "/api/help/{hid}", "/api/households/{hid}", "/api/households/{hid}/messages",
    "/api/households/{hid}/erase", "/api/audit", "/api/notifications", "/api/webhooks/whatsapp",
}


def deps(d) -> set:
    out = {d.call} if d.call else set()
    for sub in d.dependencies:
        out |= deps(sub)
    return out


def who(route: APIRoute) -> str:
    found = deps(route.dependant)
    if auth.superadmin in found:
        return "Super admin"
    if auth.admin in found:
        return "Central team (power user by permission)"
    if auth.partner_user in found:
        return "Agency"
    if auth.collector_user in found:
        return "Waste collector"
    if route.path.startswith("/api/reports/") or route.path.startswith("/api/exports/") or route.path in ("/api/audit", "/api/notifications"):
        return "Central team; agency sees own data" if route.path in ("/api/reports/requests", "/api/reports/materials",
                                                                        "/api/reports/collectors", "/api/reports/turnaround",
                                                                        "/api/reports/ratings") else "Central team"
    if route.path.startswith("/api/routing/"):
        return "Open (road routes and map file)"
    if auth.current_user in found or auth.current_session in found:
        return "Anyone signed in"
    if route.path.startswith("/api/webhooks/"):
        return "Meta (signed)"
    if route.path.startswith("/api/wa/"):
        return "Open (demo only)"
    return "Open"


def is_new(method: str, path: str, summary_given: bool) -> bool:
    if path in ("/api/partners", "/api/partners/{pid}", "/api/collectors", "/api/help", "/api/households/{hid}",
                "/api/partner/collectors/{cid}"):
        return method != "GET"
    return path in NEW or path.startswith(("/api/reports/", "/api/exports/"))


rows = []
for r in app.routes:
    if not isinstance(r, APIRoute) or not r.path.startswith("/api"):
        continue
    for m in sorted(r.methods - {"HEAD"}):
        key = f"{m} {r.path}"
        summary = WHAT.get(key) or (r.summary if r.summary else None)
        if not summary:
            print("no description:", key, file=sys.stderr)
        rows.append({"group": r.tags[0], "method": m, "path": r.path, "who": who(r), "what": summary or r.name,
                     "new": is_new(m, r.path, bool(r.summary))})
json.dump(rows, open(sys.argv[1], "w"), indent=1, ensure_ascii=False)
print(len(rows), "endpoints;", sum(x["new"] for x in rows), "new")
