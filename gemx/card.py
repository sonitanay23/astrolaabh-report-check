"""A one-page PDF report card of a check, for a buyer to keep or a listing to attach.

It carries the same verdict, rows and lab-verification steps as the on-screen result, and
says plainly what the check can and cannot tell.
"""
from datetime import datetime
from pathlib import Path

from fpdf import FPDF

from .labs import verification
from .render import FIELD_LABELS, STATUS, overall

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
GOLD, INK, GREY, LINE = (176, 141, 87), (29, 27, 24), (138, 131, 120), (235, 229, 218)
TONE = {"ok": (79, 122, 90), "bad": (168, 69, 59), "warn": (196, 154, 58), "muted": (185, 178, 166)}


class _Card(FPDF):
    def footer(self):
        self.set_y(-14)
        self.set_font("Sans", "", 7.5)
        self.set_text_color(*GREY)
        self.multi_cell(0, 3.6, "This card reports what the document says. It does not prove the document is genuine or "
                        "belongs to this stone; only the issuing lab can confirm that. Made with the AstroLaabh report "
                        "check, a prototype by Tanay Soni.", align="C")


def _text(v):
    return "" if v in (None, "") else str(v)


def report_card(result, claim_text="", claim_rows=None, second=None, report_rows=None, second_is_lab_record=False):
    rows, counts, verdict, unclear = overall(result, claim_rows, second, report_rows, second_is_lab_record)
    pdf = _Card(format="A4")
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, margin=17)
    pdf.add_font("Sans", "", str(FONTS / "DejaVuSans.ttf"))
    pdf.add_font("Sans", "B", str(FONTS / "DejaVuSans-Bold.ttf"))
    pdf.add_font("Sans", "I", str(FONTS / "DejaVuSans-Oblique.ttf"))
    pdf.add_page()
    W = pdf.epw

    # brand
    pdf.set_font("Sans", "", 17)
    pdf.set_text_color(*INK)
    pdf.cell(W, 9, "A S T R O L A A B H", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*GOLD)
    pdf.line(pdf.w / 2 - 9, pdf.get_y() + 1.5, pdf.w / 2 + 9, pdf.get_y() + 1.5)
    pdf.ln(4)
    pdf.set_font("Sans", "", 8)
    pdf.set_text_color(*GREY)
    names = result["file"] + (f" and {second['file']}" if second else "")
    pdf.cell(W, 5, f"REPORT CARD  ·  {names}  ·  {datetime.now().strftime('%d %B %Y')}", align="C",
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # verdict
    pdf.set_draw_color(*LINE)
    pdf.line(18, pdf.get_y(), pdf.w - 18, pdf.get_y())
    pdf.ln(3)
    pdf.set_font("Sans", "B", 12.5)
    pdf.set_text_color(*INK)
    pdf.multi_cell(W, 6.5, verdict, align="C", new_x="LMARGIN", new_y="NEXT")
    if rows:
        pdf.set_font("Sans", "", 9)
        pdf.set_text_color(*GREY)
        pdf.cell(W, 6, f"{counts['match']} match   ·   {counts['conflict']} do not match   ·   "
                        f"{counts['unconfirmed']} not confirmed", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.line(18, pdf.get_y(), pdf.w - 18, pdf.get_y())
    pdf.ln(4)

    if unclear:
        pdf.set_fill_color(251, 244, 230)
        pdf.set_font("Sans", "", 8.5)
        pdf.set_text_color(107, 82, 33)
        pdf.multi_cell(W, 4.6, "Need a clearer scan: the photo is blurry or faint, so the report number, date and weight "
                       "may be misread. Ask for a sharp photo taken straight on, or the original PDF.", fill=True,
                       padding=2.5, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

    def heading(t):
        pdf.ln(1)
        pdf.set_font("Sans", "B", 8)
        pdf.set_text_color(*GOLD)
        pdf.cell(W, 6, t.upper(), new_x="LMARGIN", new_y="NEXT")

    if claim_text.strip():
        heading("What the seller says")
        pdf.set_font("Sans", "I", 9.5)
        pdf.set_text_color(60, 56, 50)
        pdf.multi_cell(W, 5, f"“{claim_text.strip()[:400]}”", new_x="LMARGIN", new_y="NEXT")

    if rows:
        heading("Checks" if not second else ("Seller's report against the lab's record" if second_is_lab_record
                                            else "The two reports compared"))
        for r in rows:
            word, cls = STATUS[r["status"]]
            word = r.get("tag") or word
            y = pdf.get_y()
            pdf.set_fill_color(*TONE[cls])
            pdf.ellipse(18, y + 1.6, 2.2, 2.2, style="F")
            pdf.set_x(22)
            pdf.set_font("Sans", "B", 9.5)
            pdf.set_text_color(*INK)
            pdf.cell(W * 0.62, 5.5, r["topic"])
            pdf.set_font("Sans", "", 8.5)
            pdf.set_text_color(*TONE[cls])
            pdf.cell(W - 4 - W * 0.62, 5.5, word, align="R", new_x="LMARGIN", new_y="NEXT")
            pdf.set_x(22)
            pdf.set_font("Sans", "", 8.5)
            pdf.set_text_color(91, 85, 75)
            left, right = ("Report A", "Report B") if second and not claim_rows else ("Seller says", "Report says")
            pdf.multi_cell(W - 4, 4.1, f"{left}: {_text(r['claim']) or '—'}    {right}: {_text(r['report']) or 'not stated'}",
                           new_x="LMARGIN", new_y="NEXT")
            pdf.set_x(22)
            pdf.set_text_color(*INK)
            pdf.multi_cell(W - 4, 4.1, r["explain"], new_x="LMARGIN", new_y="NEXT")
            if r.get("action"):
                pdf.set_x(22)
                pdf.set_text_color(138, 106, 58)
                pdf.multi_cell(W - 4, 4.1, f"Next: {r['action']}", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(0.8)
            pdf.set_draw_color(*LINE)
            pdf.line(22, pdf.get_y(), pdf.w - 18, pdf.get_y())
            pdf.ln(1)

    heading("What the report says")
    for key, label in FIELD_LABELS:
        x = result["fields"][key]
        found = x["status"] == "found"
        pdf.set_font("Sans", "", 8.5)
        pdf.set_text_color(*GREY)
        pdf.cell(W * 0.3, 4.5, label)
        pdf.set_font("Sans", "B" if found else "", 8.5)
        pdf.set_text_color(*(INK if found else GREY))
        val = x["value"] if found else "Not stated"
        if found and x.get("needs_confirmation"):
            val += "  (needs confirmation, scan unclear)"
        pdf.multi_cell(W * 0.7, 4.5, val, new_x="LMARGIN", new_y="NEXT")

    v = verification(result["fields"], "\n".join(t.get("text", "") if isinstance(t, dict) else str(t)
                                                for t in result.get("transcripts", []) or []))
    heading("Confirm it with the lab")
    pdf.set_font("Sans", "", 8.5)
    pdf.set_text_color(*INK)
    steps = [f"Lab: {v['lab']}"]
    if v["url"]:
        steps.append(f"Check page: {v['url'].replace('mailto:', 'email ')}")
    steps.append(f"Enter: {', '.join(v['needs'])}"
                 + (f"  (report number {v['report_number']})" if v["report_number"] else "")
                 + (f"  (PIN {v['pin']})" if v["pin"] else ""))
    if v["lab_note"]:
        steps.append(v["lab_note"])
    for s_ in steps:
        pdf.multi_cell(W, 4.6, s_, new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())
