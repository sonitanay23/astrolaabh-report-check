"""The full extraction pipeline for one report file."""
from datetime import datetime, timezone
from pathlib import Path

from .ingest import load_pages
from .labs import verification
from .rules import interpret
from .verify import FIELDS, verify

# Facts where one misread digit changes everything (lab lookup, matching the stone)
CRITICAL = ("report_number", "report_date", "weight")
CLEARER_SCAN = ("Need a clearer scan: this photo is blurry or faint, so letters and numbers may be misread. "
                "Check the report number, date and weight against a clear photo or the original PDF "
                "before relying on them.")


def add_scan_quality(result, pages):
    """Mark facts read from an unclear photo as needing confirmation. Plain code, no AI call,
    so it can also be applied to readings saved before this check existed."""
    result["scan_quality"] = [{"page": p["page"], **p["quality"]} for p in pages if p.get("quality")]
    unclear = {q["page"] for q in result["scan_quality"] if q["unclear"]}
    result["unclear_scan"] = bool(unclear)
    for f in CRITICAL:
        x = result["fields"][f]
        if x.get("status") == "found" and x["evidence"]["page"] in unclear:
            x["needs_confirmation"] = True
    if unclear and CLEARER_SCAN not in result["warnings"]:
        result["warnings"].insert(0, CLEARER_SCAN)
    return result


def extract_report(path, llm):
    path = Path(path)
    pages = load_pages(path)
    llm_calls_before = len(llm.usage)

    # 1. make sure every page has quotable text
    not_a_report = False
    for p in pages:
        if p["text"] is None:
            text = llm.transcribe(p["image"], p["mime"])
            if text.strip().upper().startswith("NOT_A_REPORT"):
                not_a_report = True
                text = text.strip()[len("NOT_A_REPORT"):].strip()
            p["text"] = text
            p["text_source"] = "ai_transcription"

    # 2. AI picks fields with quotes, 3. code checks every quote, 4. rules interpret wording
    raw = llm.extract(pages)
    fields = verify(raw, pages)
    illegible = fields.pop("_document_has_illegible_text")
    conclusions = interpret(fields)

    # The AI's view, backed by a code rule: verified report number + weight + gemstone means it is
    # in report format, whatever a watermark says. (Whether it is GENUINE is a separate question.)
    has_core = all(fields[f]["status"] == "found" for f in ("report_number", "weight")) and \
        any(fields[f]["status"] == "found" for f in ("variety", "identity_statement"))
    is_report = has_core or (bool(raw.get("is_lab_report")) and not not_a_report)
    warnings = list(raw.get("notes") or [])
    if not is_report:
        warnings.insert(0, "This does not look like a gemstone laboratory report. Treat all fields as unknown.")
        for f in FIELDS:
            if fields[f]["status"] == "found":
                fields[f] = {"status": "unknown", "reason": "document is not a lab report",
                             "rejected_value": fields[f]["value"]}
        conclusions = interpret(fields)
    if illegible:
        warnings.append("Some text could not be read ([illegible]). Ask for a clearer scan or the original PDF.")
    if conclusions["weight_basis"] == "stated_by_client":
        warnings.append("Weight was stated by the client, not measured by the lab (often because the stone is set).")

    all_text = "\n".join(p["text"] or "" for p in pages)
    result = {
        "file": path.name,
        "processed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": llm.model,
        "is_lab_report": is_report,
        "pages": [{"page": p["page"], "text_source": p["text_source"]} for p in pages],
        "fields": fields,
        "conclusions": conclusions,
        "warnings": warnings,
        "authenticity": verification(fields, all_text),
        "transcripts": {p["page"]: p["text"] for p in pages},
        "usage": llm.usage[llm_calls_before:],
    }
    return add_scan_quality(result, pages)
