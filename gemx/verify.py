"""Checks the AI's work. A field is only kept if:
  1. its quote really appears on the page it claims (exact, or a near-exact match), and
  2. its value is actually contained in that quote.
Anything that fails becomes "unknown" with the reason recorded.
"""
import re
from difflib import SequenceMatcher

FIELDS = ["lab_name", "report_number", "report_date", "material", "variety",
          "identity_statement", "weight", "treatment", "origin"]
NEAR_MATCH = 0.90   # allows tiny transcription differences such as quote marks or spacing


def norm(s):
    s = (s or "").lower()
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"[^\w\s.\-/'%()&]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def find_quote(quote, page_text):
    """Return ("exact"|"near", score) if the quote is on the page, else (None, best score)."""
    q, t = norm(quote), norm(page_text)
    if not q:
        return None, 0.0
    if q in t:
        return "exact", 1.0
    # slide a window the size of the quote across the page and keep the best match
    best, n = 0.0, len(q)
    step = max(1, n // 4)
    for i in range(0, max(1, len(t) - n + 1), step):
        best = max(best, SequenceMatcher(None, q, t[i:i + n + 10]).ratio())
    return ("near", best) if best >= NEAR_MATCH else (None, best)


def value_in_quote(value, quote):
    """Every meaningful word of the value must appear in the quote."""
    v_words = [w for w in norm(value).split() if len(w) > 1 or w.isdigit()]
    q = norm(quote)
    return bool(v_words) and all(w in q for w in v_words)


ORIGIN_LABEL = r"^(probable geographic origin|geographic origin|country of origin|origin|provenance)\s*(is|:)?\s*"
ORIGIN_PHRASE = r"(classified as|originating from|origin is|origin:|provenance:)\s+{v}\.?$"


def origin_is_conclusion(value, page_text):
    """A place counts as the origin only if the report states it as a conclusion:
    on its own (a whole line or table cell), right after an origin label, or after
    'classified as' / 'originating from'. A place inside a background sentence does not count,
    e.g. "...deposits, in the regions of Azad Kashmir..." is NOT a Kashmir origin."""
    v = norm(value).strip(" .")
    if not v:
        return False
    for line in page_text.splitlines():
        for cell in re.split(r"\s{3,}|\t", line):
            c = norm(cell).strip(" .")
            if not c:
                continue
            if c == v or re.sub(ORIGIN_LABEL, "", c).strip(" .") == v:
                return True
            if re.search(ORIGIN_PHRASE.format(v=re.escape(v)), c):
                return True
    return False


def verify(raw, pages):
    """Turn the AI's raw answer into checked fields."""
    by_page = {p["page"]: p.get("text") or "" for p in pages}
    all_text = "\n".join(by_page.values())
    out = {}
    for f in FIELDS:
        item = raw.get(f)
        if not item or not isinstance(item, dict) or not item.get("quote"):
            out[f] = {"status": "unknown", "reason": "not stated in the report"}
            continue
        value, quote = str(item.get("value") or "").strip(), str(item["quote"]).strip()
        page = item.get("page")
        if "[illegible]" in quote.lower():
            out[f] = {"status": "unknown", "reason": "text is illegible in the document",
                      "evidence": {"page": page, "quote": quote}}
            continue
        match, score = find_quote(quote, by_page.get(page, ""))
        if not match:  # maybe the AI got the page number wrong: search every page
            for pg, txt in by_page.items():
                match, score = find_quote(quote, txt)
                if match:
                    page = pg
                    break
        if not match:
            out[f] = {"status": "unknown", "reason": "quote not found in the document (rejected)",
                      "rejected_value": value, "rejected_quote": quote, "match_score": round(score, 2)}
            continue
        # treatment may combine several labelled lines, so its words must appear somewhere
        # in the document; every other field's value must sit inside its own quote
        support = all_text if f == "treatment" else quote
        if not value_in_quote(value, support):
            out[f] = {"status": "unknown", "reason": "value is not supported by its quote (rejected)",
                      "rejected_value": value, "evidence": {"page": page, "quote": quote}}
            continue
        if f == "origin" and not origin_is_conclusion(value, by_page.get(page, "")):
            out[f] = {"status": "unknown",
                      "reason": "place is mentioned, but not as the report's origin conclusion (rejected, needs expert review)",
                      "rejected_value": value, "evidence": {"page": page, "quote": quote}}
            continue
        out[f] = {"status": "found", "value": value,
                  "evidence": {"page": page, "quote": quote, "match": match}}
    out["_document_has_illegible_text"] = "[illegible]" in all_text.lower()
    return out
