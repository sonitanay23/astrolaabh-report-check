"""Plain rules (no AI) that turn verified wording into simple, cautious conclusions.
If the wording does not clearly say something, the answer is "not_stated".
"""
import re

UNITS = {"ct": "ct", "cts": "ct", "carat": "ct", "carats": "ct", "ratti": "ratti", "g": "g", "grams": "g"}

NO_HEAT = [r"no (gemological )?(evidence|indications?) of (heat|heating|thermal)",
           r"no indications? of heating/treatment", r"\bunheated\b", r"\bnot heated\b",
           r"no (gemological )?evidence of enhancements?/treatments?",
           r"no indications? of (thermal )?enhancement",
           # AGL: "Standard" is the usual treatment for the species (heat, for ruby and sapphire)
           r"standard:\s*none",
           # wording common on Indian certificates (GTL/IIGJ, GII, IGI India)
           r"\bno heat(ing)?\b", r"\bnon[- ]?heated\b",
           r"heat(ed|ing)?(\s*treat(ed|ment))?\s*[:\-]\s*(no|none|nil|not detected|nd)\b",
           r"treatments?\s*[:\-]\s*(none|nil|no|not detected|nd)\b(?!\s*(other|except))",
           r"\b(untreated|not treated|no treatment)\b(?!\s*(other than|except))"]
# phrases that admit heating even though they contain "no ... treatment"
HEAT_EXCEPT = r"(no|without) (other )?(treatment|enhancement)s? (other than|except( for)?) (heat|heating)"
HEATED = [r"\bheated\b", r"\benhanced by heat\b", r"\bheat[- ]treat", r"\bindications? of heating\b",
          r"\bthermal(ly)? (treated|enhanced|enhancement)\b", r"(^|[\s;:(])h(\([a-d]\)|\(be\))?($|[\s;:)])"]
GENERAL_COMMENT = r"\b(commonly|typically|usually|often|generally|most \w+s are)\b"
CLARITY = r"\b(clarity enhance\w*|oil|oiled|resin|filler|fissure[- ]fill\w*|f1|f2|f3|glass[- ]fill\w*|lead[- ]glass|composite|cavity[- ]fill\w*)\b"
CLARITY_NONE = r"clarity enhancement:?\s*none|clarity:?\s*none"
LAB_GROWN = r"\b(synthetic|laboratory[- ]grown|lab[- ]grown|lab[- ]created|man[- ]made|created|imitation|simulant|glass)\b"
COMPOSITE = r"\b(composite|lead[- ]glass[- ]filled|glass[- ]filled)\b"
NATURAL = r"\bnatural\b"


def parse_weight(text):
    """'Stated by Client 20.73 cts' -> (20.73, 'ct', 'stated_by_client')"""
    t = (text or "").lower()
    # Indian certificates often give both, e.g. "5.77 Ratti (5.25 Cts)": prefer the carat figure
    m = (re.search(r"(\d+(?:[.,]\d+)?)\s*(cts?|carats?)\b", t)
         or re.search(r"(\d+(?:[.,]\d+)?)\s*(ratti|grams?|g)\b", t))
    if not m:
        return None, None, None
    value = float(m.group(1).replace(",", "."))
    unit = UNITS.get(m.group(2), m.group(2))
    if re.search(r"stated by (the )?(client|customer|submitter)|as stated|declared", t):
        basis = "stated_by_client"
    elif re.search(r"\b(approx|approximately|estimated|est\.)\b", t):
        basis = "approximate"
    else:
        basis = "as_reported_by_lab"
    return value, unit, basis


def heat_status(treatment_text):
    t = (treatment_text or "").lower()
    if not t:
        return "not_stated"
    if re.search(HEAT_EXCEPT, t) or re.search(r"heat(ed|ing)?\s*[:\-]\s*yes\b", t):
        return "heated"
    if any(re.search(p, t) for p in NO_HEAT):
        return "no_evidence_of_heating"
    if any(re.search(p, t) for p in HEATED):
        # a sentence like "sapphires are commonly heated" is background, not a finding
        if re.search(GENERAL_COMMENT, t) and not re.search(r"enhanced by heat|indications? of heating|\bh\b", t):
            return "not_stated"
        return "heated"
    return "not_stated"


def clarity_status(treatment_text):
    t = (treatment_text or "").lower()
    if re.search(CLARITY_NONE, t):
        return "none_reported"
    if re.search(r"no (gemological )?evidence of enhancements?/treatments?|no indications? of heating/treatment", t):
        return "none_reported"
    if re.search(r"standard:\s*clarity\b", t) or re.search(CLARITY, t):
        return "clarity_enhanced"
    return "not_stated"


def natural_status(identity_text):
    t = (identity_text or "").lower()
    if re.search(COMPOSITE, t):
        return "composite"
    if re.search(LAB_GROWN, t):
        return "laboratory_grown"
    if re.search(NATURAL, t):
        return "natural"
    return "not_stated"


def interpret(fields):
    """Add cautious, rule-based conclusions next to the verified wording."""
    val = lambda f: fields[f]["value"] if fields[f]["status"] == "found" else None
    w_value, w_unit, w_basis = parse_weight(val("weight"))
    treatment = val("treatment")
    return {
        "natural_status": natural_status(val("identity_statement") or val("material")),
        "weight_value": w_value,
        "weight_unit": w_unit,
        "weight_basis": w_basis,
        "heat_status": heat_status(treatment),
        "clarity_enhancement": clarity_status(treatment),
        "origin_stated": val("origin") is not None,
    }
