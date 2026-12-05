"""Draws the PRIDE entity relationship diagram on an A0 landscape page.

    python erd_a0.py schema.json out.pdf

schema.json comes from the FastAPI models (see export_schema.py in this folder),
so the poster always matches the code. Needs reportlab.
"""
import json
import sys
from datetime import date
from pathlib import Path

from reportlab.lib.colors import Color, HexColor, white
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

FONTS = "/System/Library/Fonts/Supplemental/"
pdfmetrics.registerFont(TTFont("Arial", FONTS + "Arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", FONTS + "Arial Bold.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Italic", FONTS + "Arial Italic.ttf"))

PAGE_W, PAGE_H = 1189 * mm, 841 * mm  # A0 landscape
INK, INK2, INK3, LINE = HexColor("#16202B"), HexColor("#4A5A6A"), HexColor("#8496A6"), HexColor("#E2E8EF")
BRAND, ACCENT = HexColor("#0F766E"), HexColor("#E07B39")

DOMAINS = {
    "Pickup requests": "#0F766E",
    "Households and WhatsApp": "#E07B39",
    "Tracking, messages and alerts": "#8A5CD1",
    "Partners and people": "#2F7FD1",
    "Questionnaires and personas": "#C2506A",
    "Places and materials": "#3FA68A",
    "Sign-in and help": "#6B7C8C",
    "Document library": "#A16207",
}
TABLES = {  # table: (domain, one-line purpose)
    "pickup_request": ("Pickup requests", "A household's pickup booking, from WhatsApp to rating"),
    "request_item": ("Pickup requests", "Waste types the household said it has"),
    "pickup_item": ("Pickup requests", "Weight per material, recorded after collection"),
    "rating": ("Pickup requests", "Household's punctuality and behaviour scores"),
    "household": ("Households and WhatsApp", "A person using the WhatsApp service; profile and consent"),
    "query": ("Households and WhatsApp", "A question a household asked on WhatsApp, for the team to answer"),
    "query_reply": ("Households and WhatsApp", "The team's replies, sent back on WhatsApp"),
    "message": ("Households and WhatsApp", "Every WhatsApp message in and out"),
    "routing": ("Tracking, messages and alerts", "Central team sends a request to a partner; accepted or denied"),
    "assignment": ("Tracking, messages and alerts", "Partner assigns a collector; every reassignment kept"),
    "notification": ("Tracking, messages and alerts", "SMS, WhatsApp and app messages with delivery status"),
    "alert": ("Tracking, messages and alerts", "Denials, requests past 72 hours, low ratings"),
    "event": ("Tracking, messages and alerts", "Audit trail and request timeline"),
    "partner": ("Partners and people", "DWCC, SHG or waste-picker collective"),
    "partner_zone": ("Partners and people", "Zones a partner covers"),
    "partner_material": ("Partners and people", "Waste types a partner takes"),
    "collector": ("Partners and people", "Waste collector under a partner; basic phone, SMS only"),
    "app_user": ("Partners and people", "Central team and partner coordinators who sign in"),
    "festival": ("Questionnaires and personas", "Festival and event calendar used to target questions"),
    "campaign": ("Questionnaires and personas", "Season and event; each household gets its own sequence"),
    "document": ("Document library", "Admin uploads; draft or published; soft delete"),
    "document_version": ("Document library", "Every file a document has had"),
    "document_event": ("Document library", "Who uploaded, edited, published or deleted"),
    "question_set": ("Questionnaires and personas", "Team-built, personal, or one person's campaign sequence"),
    "set_question": ("Questionnaires and personas", "Which questions are in a set, in order"),
    "question": ("Questionnaires and personas", "Question bank: who it suits, theme, translations"),
    "questionnaire_send": ("Questionnaires and personas", "A set sent to one household"),
    "answer": ("Questionnaires and personas", "One household's answer to one question"),
    "persona_trait": ("Questionnaires and personas", "Persona built from answers, with its source"),
    "zone": ("Places and materials", "Pilot zones in Bengaluru"),
    "material": ("Places and materials", "Waste types and monthly rate per kg"),
    "auth_session": ("Sign-in and help", "JWT issued to the MIS or app; expiry, sign-out"),
    "login_event": ("Sign-in and help", "Where and when someone signed in"),
    "help_article": ("Sign-in and help", "Knowledge base in the partner app"),
}
# Columns, left to right, in the order the work flows. Links to the lookup
# tables in LABEL_ONLY are written on the row instead of drawn as lines.
COLUMNS = [
    ["festival", "campaign", "question_set", "set_question", "question"],
    ["persona_trait", "answer", "questionnaire_send", "household", "message"],
    ["pickup_request", "request_item", "pickup_item", "rating", "query", "query_reply"],
    ["routing", "assignment", "notification", "alert", "event"],
    ["partner", "partner_zone", "partner_material", "collector", "app_user"],
    ["zone", "material", "auth_session", "login_event", "help_article"],
    ["document", "document_version", "document_event"],
]
LABEL_ONLY = {"zone", "material"}

TECH = [
    ("API", "Python 3.11+, FastAPI (REST, OpenAPI docs)"),
    ("Database", "MySQL 8 (InnoDB, utf8mb4), SQLAlchemy 2"),
    ("Web MIS", "React 18 (Vite)"),
    ("Charts", "Apache ECharts (open source, Apache 2.0)"),
    ("Partner app", "Flutter, Android"),
    ("Security", "Every web and app call carries a signed JWT (HS256). Access token expires after JWT_ACCESS_MINUTES; refresh token after JWT_REFRESH_DAYS. Sign-out, password reset or switching a user off revokes it (auth_session)."),
    ("API docs", "OpenAPI at /api/docs; 117 endpoints in 15 groups"),
]
LABEL_LINKS = {("pickup_request", "partner_id"), ("pickup_request", "collector_id"), ("rating", "collector_id")}

MARGIN = 28 * mm
TOP = PAGE_H - 118 * mm  # below the title block
BOX_W = 146 * mm
HEAD_H, CAP_H, ROW_H, GAP = 13.5 * mm, 8.5 * mm, 9.6 * mm, 13 * mm


def layout(schema):
    col_gap = (PAGE_W - 2 * MARGIN - len(COLUMNS) * BOX_W) / (len(COLUMNS) - 1)
    boxes = {}
    for ci, names in enumerate(COLUMNS):
        x = MARGIN + ci * (BOX_W + col_gap)
        y = TOP
        for n in names:
            h = HEAD_H + CAP_H + len(schema[n]) * ROW_H
            boxes[n] = {"x": x, "top": y, "h": h, "col": ci}
            y -= h + GAP
    return boxes


def row_y(box, i):
    return box["top"] - HEAD_H - CAP_H - (i + 0.5) * ROW_H


def alpha(hexc, a):
    c = HexColor(hexc)
    return Color(c.red, c.green, c.blue, alpha=a)


def crow(c, x, y, direction):
    """Many end: three prongs opening towards the table."""
    d = 4.2 * mm * direction
    c.line(x, y, x + d, y)
    c.line(x, y + 2.4 * mm, x + d, y)
    c.line(x, y - 2.4 * mm, x + d, y)


def bar(c, x, y, direction):
    """One end: a short cross bar."""
    bx = x + 3 * mm * direction
    c.line(bx, y - 2.4 * mm, bx, y + 2.4 * mm)


def draw_links(c, schema, boxes):
    for src, cols in schema.items():
        for i, col in enumerate(cols):
            for target in col["fk"]:
                tname = target.split(".")[0]
                if tname in LABEL_ONLY or (src, col["name"]) in LABEL_LINKS:
                    continue
                s, t = boxes[src], boxes[tname]
                ys, yt = row_y(s, i), row_y(t, 0)
                c.setStrokeColor(alpha(DOMAINS[TABLES[src][0]], 0.8))
                c.setLineWidth(0.7 * mm)
                if s["col"] == t["col"]:
                    # Same column: loop out of the left side.
                    x0 = x1 = s["x"]
                    bulge = min(46 * mm, 12 * mm + abs(ys - yt) * 0.12)
                    p = c.beginPath()
                    p.moveTo(x0, ys)
                    p.curveTo(x0 - bulge, ys, x1 - bulge, yt, x1, yt)
                    c.drawPath(p, stroke=1, fill=0)
                    crow(c, x0, ys, -1)
                    bar(c, x1, yt, -1)
                    continue
                right = t["col"] > s["col"]
                x0 = s["x"] + (BOX_W if right else 0)
                x1 = t["x"] + (0 if right else BOX_W)
                k = abs(x1 - x0) * 0.5
                d = 1 if right else -1
                p = c.beginPath()
                p.moveTo(x0, ys)
                p.curveTo(x0 + d * k, ys, x1 - d * k, yt, x1, yt)
                c.drawPath(p, stroke=1, fill=0)
                one_to_one = col["unique"]
                (bar if one_to_one else crow)(c, x0, ys, d)
                bar(c, x1, yt, -d)


def fit(text, font, size, width):
    while pdfmetrics.stringWidth(text, font, size) > width and len(text) > 4:
        text = text[:-2] + "…"
    return text


def draw_table(c, name, cols, box):
    domain, caption = TABLES[name]
    colr = HexColor(DOMAINS[domain])
    x, top, h = box["x"], box["top"], box["h"]
    # body
    c.setFillColor(white)
    c.setStrokeColor(LINE)
    c.setLineWidth(0.5 * mm)
    c.roundRect(x, top - h, BOX_W, h, 2.5 * mm, stroke=1, fill=1)
    # header
    c.setFillColor(colr)
    p = c.beginPath()
    r = 2.5 * mm
    p.moveTo(x, top - HEAD_H)
    p.lineTo(x, top - r)
    p.arcTo(x, top - 2 * r, x + 2 * r, top, startAng=180, extent=-90)
    p.lineTo(x + BOX_W - r, top)
    p.arcTo(x + BOX_W - 2 * r, top - 2 * r, x + BOX_W, top, startAng=90, extent=-90)
    p.lineTo(x + BOX_W, top - HEAD_H)
    p.close()
    c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(white)
    c.setFont("Arial-Bold", 22)
    c.drawString(x + 4.5 * mm, top - HEAD_H + 4.2 * mm, name)
    c.setFont("Arial", 12.5)
    c.drawRightString(x + BOX_W - 4.5 * mm, top - HEAD_H + 4.8 * mm, f"{len(cols)} columns")
    # caption
    c.setFillColor(alpha(DOMAINS[domain], 0.10))
    c.rect(x + 0.25 * mm, top - HEAD_H - CAP_H, BOX_W - 0.5 * mm, CAP_H, stroke=0, fill=1)
    c.setFillColor(INK2)
    c.setFont("Arial-Italic", 13.5)
    c.drawString(x + 4.5 * mm, top - HEAD_H - CAP_H + 2.9 * mm, fit(caption, "Arial-Italic", 13.5, BOX_W - 9 * mm))
    # rows
    for i, col in enumerate(cols):
        y = row_y(box, i)
        if i:
            c.setStrokeColor(LINE)
            c.setLineWidth(0.25 * mm)
            c.line(x + 3 * mm, y + ROW_H / 2, x + BOX_W - 3 * mm, y + ROW_H / 2)
        tag, tag_color = ("PK", ACCENT) if col["pk"] else ("FK", colr) if col["fk"] else ("UQ", INK3) if col["unique"] else ("", INK)
        if tag:
            c.setFillColor(tag_color)
            c.setFont("Arial-Bold", 12.5)
            c.drawString(x + 4.5 * mm, y - 1.7 * mm, tag)
        c.setFillColor(INK if not col["nullable"] else INK2)
        font = "Arial-Bold" if col["pk"] else ("Arial-Italic" if col["nullable"] else "Arial")
        c.setFont(font, 17.5)
        c.drawString(x + 17 * mm, y - 2.2 * mm, col["name"])
        typ = col["type"].replace("VARCHAR", "varchar").replace("INTEGER", "int").replace("DATETIME", "datetime") \
            .replace("BOOL", "bool").replace("FLOAT", "float").replace("TEXT", "text").replace("DATE", "date")
        if col["fk"]:
            typ += "  → " + col["fk"][0].split(".")[0]
        c.setFillColor(INK3)
        c.setFont("Arial", 13.5)
        c.drawRightString(x + BOX_W - 4.5 * mm, y - 1.7 * mm, typ)


def draw_title(c, schema, logos: Path):
    nfk = sum(len(col["fk"]) for cols in schema.values() for col in cols)
    c.setFillColor(BRAND)
    c.setFont("Arial-Bold", 64)
    c.drawString(MARGIN, PAGE_H - 52 * mm, "PRIDE data model")
    c.setFillColor(INK2)
    c.setFont("Arial", 24)
    c.drawString(MARGIN, PAGE_H - 66 * mm,
                 f"Entity relationship diagram  ·  {len(schema)} tables  ·  {nfk} relationships  ·  MySQL 8  ·  FastAPI  ·  React  ·  JWT")
    c.setFont("Arial", 16)
    c.setFillColor(INK3)
    c.drawString(MARGIN, PAGE_H - 77 * mm,
                 "WhatsApp chatbot, central MIS and partner app for doorstep dry-waste collection in Bengaluru. "
                 "Columns follow the work: questionnaires and campaigns, households, requests, tracking, partners, reference data, documents.")
    # logos, right-aligned, sized to look balanced
    x = PAGE_W - MARGIN
    for f, w, h in (("saamuhika-shakti.png", 56, 22), ("bbc-media-action.png", 72, 14),
                    ("hasiru-dala.png", 39, 22), ("waste-pickers-union.png", 22, 23)):  # drawn right to left
        x -= w * mm
        c.drawImage(str(logos / f), x, PAGE_H - 54 * mm + (22 - h) * mm / 2, w * mm, h * mm, mask="auto")
        x -= 16 * mm
    c.setStrokeColor(LINE)
    c.setLineWidth(0.6 * mm)
    c.line(MARGIN, PAGE_H - 88 * mm, PAGE_W - MARGIN, PAGE_H - 88 * mm)
    # domain key across the top
    x, y = MARGIN, PAGE_H - 101 * mm
    c.setFont("Arial-Bold", 14)
    for name, hexc in DOMAINS.items():
        c.setFillColor(HexColor(hexc))
        c.roundRect(x, y - 1 * mm, 9 * mm, 6 * mm, 1.2 * mm, stroke=0, fill=1)
        c.setFillColor(INK)
        c.drawString(x + 12 * mm, y, name)
        x += 12 * mm + pdfmetrics.stringWidth(name, "Arial-Bold", 14) + 16 * mm


def draw_legend(c, boxes):
    last = boxes["document_event"]
    x, top = last["x"], last["top"] - last["h"] - 18 * mm
    w, h = BOX_W, 108 * mm
    c.setFillColor(HexColor("#F4F6F9"))
    c.setStrokeColor(LINE)
    c.roundRect(x, top - h, w, h, 2.5 * mm, stroke=1, fill=1)
    c.setFillColor(INK)
    c.setFont("Arial-Bold", 20)
    c.drawString(x + 5 * mm, top - 11 * mm, "How to read this")
    y = top - 21 * mm
    rows = [
        ("PK", ACCENT, "Primary key"),
        ("FK", BRAND, "Foreign key: → shows the table it points to"),
        ("UQ", INK3, "Must be unique"),
    ]
    for tag, colr, text in rows:
        c.setFillColor(colr)
        c.setFont("Arial-Bold", 14)
        c.drawString(x + 5 * mm, y, tag)
        c.setFillColor(INK2)
        c.setFont("Arial", 14.5)
        c.drawString(x + 18 * mm, y, text)
        y -= 10 * mm
    c.setFont("Arial-Italic", 14.5)
    c.drawString(x + 18 * mm, y, "italic name: optional (can be empty)")
    y -= 12 * mm
    c.setStrokeColor(INK2)
    c.setLineWidth(0.7 * mm)
    c.line(x + 6 * mm, y + 1.5 * mm, x + 30 * mm, y + 1.5 * mm)
    crow(c, x + 6 * mm, y + 1.5 * mm, 1)
    bar(c, x + 30 * mm, y + 1.5 * mm, -1)
    c.setFillColor(INK2)
    c.setFont("Arial", 14.5)
    c.drawString(x + 36 * mm, y, "many rows  →  one row")
    y -= 10 * mm
    c.line(x + 6 * mm, y + 1.5 * mm, x + 30 * mm, y + 1.5 * mm)
    bar(c, x + 6 * mm, y + 1.5 * mm, 1)
    bar(c, x + 30 * mm, y + 1.5 * mm, -1)
    c.drawString(x + 36 * mm, y, "one row  →  one row (rating)")
    y -= 13 * mm
    for line in ("Links to zone and material, and a request's current",
                 "partner and collector, are written on the row", "(→ zone) rather than drawn, to keep lines short."):
        c.drawString(x + 5 * mm, y, line)
        y -= 7.5 * mm


def wrap(text, font, size, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if pdfmetrics.stringWidth(t, font, size) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + [cur]


def draw_tech(c, boxes):
    """Technology panel under the sign-in tables."""
    last = boxes["help_article"]
    x, top, w = last["x"], last["top"] - last["h"] - 18 * mm, BOX_W
    rows = [(k, wrap(v, "Arial", 14, w - 40 * mm)) for k, v in TECH]
    h = 21 * mm + sum(len(ls) * 6.6 * mm + 3.4 * mm for _, ls in rows) + 2 * mm
    c.setFillColor(HexColor("#F4F6F9"))
    c.setStrokeColor(LINE)
    c.setLineWidth(0.5 * mm)
    c.roundRect(x, top - h, w, h, 2.5 * mm, stroke=1, fill=1)
    c.setFillColor(INK)
    c.setFont("Arial-Bold", 20)
    c.drawString(x + 5 * mm, top - 11 * mm, "Technology")
    y = top - 21 * mm
    for k, ls in rows:
        c.setFillColor(BRAND)
        c.setFont("Arial-Bold", 14)
        c.drawString(x + 5 * mm, y, k)
        c.setFillColor(INK2)
        c.setFont("Arial", 14)
        for ln in ls:
            c.drawString(x + 36 * mm, y, ln)
            y -= 6.6 * mm
        y -= 3.4 * mm
    return top - h


def main(schema_path, out_path):
    schema = json.load(open(schema_path))
    missing = set(schema) ^ set(TABLES)
    if missing:
        raise SystemExit(f"Tables out of sync with the models: {sorted(missing)}")
    boxes = layout(schema)
    c = canvas.Canvas(out_path, pagesize=(PAGE_W, PAGE_H))
    c.setTitle("PRIDE data model (ERD)")
    c.setAuthor("InDev Consultancy")
    c.setFillColor(white)
    c.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
    draw_title(c, schema, Path(__file__).resolve().parents[1] / "web" / "public" / "logos")
    draw_links(c, schema, boxes)
    for n, cols in schema.items():
        draw_table(c, n, cols, boxes[n])
    draw_legend(c, boxes)
    tech_bottom = draw_tech(c, boxes)
    c.setFillColor(INK3)
    c.setFont("Arial", 12)
    c.drawString(MARGIN, 14 * mm, f"Generated from prototype/backend/app/models.py on {date.today():%-d %B %Y}  ·  Draft for discussion  ·  A0 (1189 × 841 mm)")
    c.drawRightString(PAGE_W - MARGIN, 14 * mm, "BBC Media Action  ·  Saamuhika Shakti  ·  PRIDE")
    lowest = min([b["top"] - b["h"] for b in boxes.values()] + [tech_bottom])
    if lowest < 24 * mm:
        print(f"warning: tables reach {lowest / mm:.0f} mm from the bottom edge")
    c.showPage()
    c.save()
    print("wrote", out_path)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
