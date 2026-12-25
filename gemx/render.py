"""Turns a checked report into a clean, printable AstroLaabh document (one HTML file).
Open it in any browser; Cmd+P -> Save as PDF to share it."""
from datetime import datetime
from html import escape

from .compare import summarise
from .labs import verification

FIELD_LABELS = [("lab_name", "Laboratory"), ("report_number", "Report number"), ("report_date", "Report date"),
                ("variety", "Gemstone"), ("material", "Species"), ("identity_statement", "Natural or lab-grown"),
                ("weight", "Weight"), ("treatment", "Treatment"), ("origin", "Origin")]
STATUS = {
    "match": ("Matches", "ok"),
    "conflict": ("Does not match", "bad"),
    "unconfirmed": ("Not confirmed by the report", "warn"),
    "note": ("For reference", "muted"),
}

CSS = """
@page { size: A4; margin: 18mm 16mm; }
* { box-sizing: border-box; }
body { margin: 0; background: #f6f3ee; color: #1d1b18; font: 15px/1.6 -apple-system, "Helvetica Neue", Arial, sans-serif; }
.page { max-width: 780px; margin: 40px auto; background: #fff; padding: 56px 64px; border: 1px solid #ebe5da; }
.brand { text-align: center; margin-bottom: 36px; }
.brand h1 { font: 500 34px/1 Georgia, "Times New Roman", serif; letter-spacing: .32em; margin: 0; text-transform: uppercase; }
.brand .rule { width: 56px; height: 1px; background: #b08d57; margin: 16px auto 12px; }
.brand p { margin: 0; color: #8a8378; font-size: 13px; letter-spacing: .08em; text-transform: uppercase; }
.meta { text-align: center; color: #8a8378; font-size: 13px; margin-top: 6px; }
.verdict { border-top: 1px solid #ebe5da; border-bottom: 1px solid #ebe5da; padding: 22px 0; margin: 8px 0 36px; text-align: center; }
.verdict h2 { font: 400 21px/1.4 Georgia, serif; margin: 0 0 12px; }
.chips span { display: inline-block; margin: 0 6px; font-size: 13px; color: #5b554b; }
.dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; vertical-align: 1px; }
.ok .dot, .dot.ok { background: #4f7a5a; } .bad .dot, .dot.bad { background: #a8453b; }
.warn .dot, .dot.warn { background: #c49a3a; } .muted .dot, .dot.muted { background: #b9b2a6; }
h3 { font: 500 12px/1 -apple-system, Arial, sans-serif; letter-spacing: .16em; text-transform: uppercase; color: #b08d57; margin: 40px 0 16px; }
.facts { width: 100%; border-collapse: collapse; }
.facts td { padding: 11px 0; border-bottom: 1px solid #f0ebe2; vertical-align: top; }
.facts td.k { width: 34%; color: #8a8378; font-size: 13.5px; padding-right: 16px; }
.facts .v { font-weight: 500; }
.ev { display: block; color: #9a9387; font-size: 12.5px; font-style: italic; margin-top: 2px; }
.unknown { color: #b9b2a6; font-weight: 400 !important; }
.claim { font: italic 400 18px/1.5 Georgia, serif; color: #3c3832; margin: 0; padding-left: 16px; border-left: 2px solid #b08d57; }
.item { padding: 16px 0; border-bottom: 1px solid #f0ebe2; }
.item .top { display: flex; justify-content: space-between; gap: 16px; }
.item .topic { font-weight: 600; }
.item .tag { font-size: 12.5px; color: #5b554b; white-space: nowrap; }
.item .cmp { color: #5b554b; font-size: 14px; margin: 4px 0; }
.item .cmp b { font-weight: 500; color: #1d1b18; }
.item .why { margin: 4px 0 0; }
.item .act { margin: 6px 0 0; font-size: 14px; color: #8a6a3a; }
ul.steps { padding-left: 18px; margin: 0; } ul.steps li { margin: 6px 0; }
.rescan { background: #fbf4e6; border: 1px solid #ecd9b0; padding: 14px 18px; margin: -18px 0 30px; font-size: 14px; color: #6b5221; }
.rescan b { color: #4a3812; }
.check { display: inline-block; margin-left: 8px; font-size: 12px; color: #a07a2a; }
.note { background: #faf7f1; border: 1px solid #efe7d8; padding: 14px 18px; font-size: 14px; color: #5b554b; }
.foot { margin-top: 44px; padding-top: 18px; border-top: 1px solid #ebe5da; color: #9a9387; font-size: 12px; text-align: center; }
.verify { border: 1px solid #e4d6bb; background: #fdfaf4; padding: 18px 22px; }
.verify .lab { font: 500 17px/1.4 Georgia, serif; margin: 0 0 8px; }
.verify ol { margin: 0; padding-left: 20px; } .verify li { margin: 6px 0; }
.verify code { font: 600 15px/1 Menlo, monospace; background: #fff; border: 1px solid #e4d6bb; padding: 2px 7px; }
.verify a { color: #8a6a3a; } .small { font-size: 13px; color: #8a8378; margin: 10px 0 0; }
@media print { body { background: #fff; } .page { border: 0; margin: 0; padding: 0; max-width: none; } }
"""


def _fact(result, key, label):
    x = result["fields"][key]
    if x["status"] == "found":
        ev = x["evidence"]
        flag = "<span class='check'>● needs confirmation, scan unclear</span>" if x.get("needs_confirmation") else ""
        return (f"<tr><td class='k'>{label}</td><td><span class='v'>{escape(x['value'])}</span>{flag}"
                f"<span class='ev'>Page {ev['page']} · “{escape(ev['quote'][:140])}”</span></td></tr>")
    reason = x["reason"]
    if "rejected_value" in x:
        reason += f" · the AI suggested “{escape(str(x['rejected_value']))}”"
    return f"<tr><td class='k'>{label}</td><td><span class='v unknown'>Not stated</span><span class='ev'>{escape(reason)}</span></td></tr>"


def _items(rows, left="Seller says", right="Report says"):
    out = []
    for r in rows:
        word, cls = STATUS[r["status"]]
        word = r.get("tag") or word
        claim = escape(str(r["claim"])) if r["claim"] not in (None, "") else "—"
        rep = escape(str(r["report"])) if r["report"] not in (None, "") else "not stated"
        ev = f"<span class='ev'>Page {r['evidence']['page']} · “{escape(r['evidence']['quote'][:120])}”</span>" \
            if r.get("evidence") else ""
        act = f"<p class='act'>Next: {escape(r['action'])}</p>" if r.get("action") else ""
        out.append(f"<div class='item {cls}'><div class='top'><span class='topic'>{escape(r['topic'])}</span>"
                   f"<span class='tag'><span class='dot'></span>{word}</span></div>"
                   f"<p class='cmp'>{left} <b>{claim}</b> · {right} <b>{rep}</b></p>{ev}"
                   f"<p class='why'>{escape(r['explain'])}</p>{act}</div>")
    return "\n".join(out)


def _verify_block(result, lab_record_given):
    a = result.get("authenticity", {})
    if "url" not in a:   # results saved by an older version: work it out again
        a = verification(result["fields"], "\n".join(str(t) for t in result.get("transcripts", {}).values()))
    num = a.get("report_number")
    url = a.get("url")
    steps = []
    if url and url.startswith("mailto:"):
        steps.append(f"Email the lab at <a href='{escape(url)}'>{escape(url[7:])}</a>")
    elif url:
        steps.append(f"Open <a href='{escape(url)}'>{escape(url)}</a>")
    else:
        steps.append("Find the issuing lab's report verification page")
    enter = f"Enter the report number <code>{escape(num)}</code>" if num else "Enter the report number (not readable here)"
    if a.get("pin"):
        enter += f" and the PIN <code>{escape(a['pin'])}</code>"
    steps.append(enter)
    if lab_record_given:
        steps.append("Done: the lab's record was compared with this document below.")
    else:
        steps.append("Check the lab shows the same stone, weight and treatment as this document. "
                     "To compare automatically, save the lab's result page as a PDF and run the check again "
                     "with <code>--lab-record</code>.")
    notes = [a.get("lab_note") or ""]
    if a.get("printed_verification_site"):
        notes.append(f"The report itself names {escape(a['printed_verification_site'])} for verification.")
    notes.append(f"Automatic check: {escape(a['automatic'])}" if a.get("automatic")
                 else "Automatic check: not offered by this lab, so a person checks it.")
    return (f"<div class='verify'><p class='lab'>{escape(a.get('lab') or 'Unknown lab')}</p><ol>"
            + "".join(f"<li>{x}</li>" for x in steps) + "</ol>"
            + f"<p class='small'>{' '.join(n for n in notes if n)}</p></div>")


def overall(result, claim_rows=None, second=None, report_rows=None, second_is_lab_record=False):
    """The rows that count, their tallies and the one-line verdict (shared by the page and the PDF card)."""
    rows = (claim_rows or []) + [r for r in (report_rows or []) if r["status"] != "note"]
    counts, verdict = summarise(rows)
    if report_rows and not claim_rows and not second_is_lab_record:
        if counts["conflict"]:
            verdict = "Do not proceed yet: the two reports disagree."
        elif counts["unconfirmed"]:
            verdict = "Proceed with care: the two reports do not cover the same points."
        elif rows:
            verdict = "The two reports agree on everything that was checked."
    if second_is_lab_record and any(r["status"] == "conflict" for r in (report_rows or [])):
        verdict = "The seller's report does not match the lab's own record. Treat the document as unreliable."
    unclear = [r for r in (result, second) if r and r.get("unclear_scan")]
    if unclear and not (second_is_lab_record and verdict.startswith("The seller's report does not match")):
        verdict = "Need a clearer scan before deciding."
    if not result["is_lab_report"]:
        verdict = "This file does not look like a gemstone laboratory report."
    return rows, counts, verdict, unclear


def render(result, claim=None, claim_rows=None, second=None, report_rows=None, second_is_lab_record=False):
    rows, counts, verdict, unclear = overall(result, claim_rows, second, report_rows, second_is_lab_record)
    chips = (f"<div class='chips'><span class='ok'><span class='dot'></span>{counts['match']} match</span>"
             f"<span class='bad'><span class='dot'></span>{counts['conflict']} {'does' if counts['conflict'] == 1 else 'do'} not match</span>"
             f"<span class='warn'><span class='dot'></span>{counts['unconfirmed']} not confirmed</span></div>") if rows else ""

    facts = "\n".join(_fact(result, k, label) for k, label in FIELD_LABELS)
    html = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            f"<title>AstroLaabh · Report check · {escape(result['file'])}</title><style>{CSS}</style></head><body><div class='page'>",
            "<div class='brand'><h1>AstroLaabh</h1><div class='rule'></div><p>Gemstone report check</p></div>",
            f"<p class='meta'>{escape(result['file'])} · checked {datetime.now().strftime('%d %B %Y')}</p>",
            f"<div class='verdict'><h2>{escape(verdict)}</h2>{chips}</div>"]
    for r in unclear:
        why = " and ".join(sorted({w for q in r.get("scan_quality", []) if q["unclear"] for w in q["reasons"]}))
        html.append(f"<div class='rescan'><b>Need a clearer scan.</b> {escape(r['file'])} is {escape(why or 'unclear')}, "
                    "so letters and numbers may be misread. The report number, date and weight are marked "
                    "“needs confirmation” below. Ask the seller for a sharp, well-lit photo taken straight on, "
                    "or the original PDF, and check again.</div>")

    if claim:
        html.append(f"<h3>The seller's claim</h3><p class='claim'>“{escape(claim['text'])}”</p>")
    if claim_rows:
        html.append("<h3>Claim against report</h3>" + _items(claim_rows))

    html.append(f"<h3>The stone, as the report states it</h3><table class='facts'>{facts}</table>")

    if second is not None:
        title = "Checked against the lab's own record" if second_is_lab_record else "Compared with a second report"
        right = "Lab's record" if second_is_lab_record else "Second report"
        left = "Seller's report" if second_is_lab_record else "First report"
        html.append(f"<h3>{title}</h3><p class='meta' style='text-align:left'>"
                    f"{escape(result['file'])} against {escape(second['file'])}</p>"
                    + _items(report_rows or [], left=left, right=right))

    notes = [n for n in list(result["warnings"]) + (list(second["warnings"]) if second else [])
             if not n.startswith("Need a clearer scan")]   # already shown at the top
    if notes:
        html.append("<h3>Please note</h3><div class='note'>" + "<br>".join(escape(n) for n in notes) + "</div>")

    actions = []
    for r in rows:
        if r.get("action") and r["action"] not in actions:
            actions.append(r["action"])
    if not second_is_lab_record:
        actions.append("Confirm the report with the lab that issued it (see below).")
    html.append("<h3>Next steps</h3><ul class='steps'>" + "".join(f"<li>{escape(a)}</li>" for a in actions) + "</ul>")
    html.append("<h3>Confirm with the lab</h3>" + _verify_block(result, second_is_lab_record))

    models = sorted({u["model"] for u in result.get("usage", [])})
    html.append("<div class='foot'>This check reads what the document says, with the page and words for every detail. "
                "It does not prove the document is genuine or that it belongs to this stone.<br>"
                f"Read with {escape(', '.join(models) or result['model'])} · conclusions by fixed rules, not AI.</div>")
    html.append("</div></body></html>")
    return "\n".join(html)
