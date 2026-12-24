"""Read a seller's claim (free text) into checkable parts, using plain rules (no AI),
so the claim side of a comparison can never be invented either.

Example: "Unheated Kashmir Neelam, 5.2 ct, natural, GRS certified"
 -> variety: Sapphire (blue), heat: unheated, origin: Kashmir, weight: 5.2 ct, natural: natural
"""
import re

# Indian trade names -> what a lab report calls them
VARIETIES = [
    (r"\bneelam\b|\bblue sapphire\b", "Sapphire", "blue"),
    (r"\bpukhraj\b|\bpukhraaj\b|\byellow sapphire\b", "Sapphire", "yellow"),
    (r"\bmanik\b|\bmanikya\b|\bruby\b", "Ruby", None),
    (r"\bpanna\b|\bemerald\b", "Emerald", None),
    (r"\bsapphire\b", "Sapphire", None),
    (r"\bhessonite\b|\bgomed\b", "Hessonite garnet", None),
    (r"\bcat'?s?[- ]eye\b|\blehsunia\b", "Chrysoberyl cat's-eye", None),
    (r"\bmoti\b|\bpearl\b", "Pearl", None),
    (r"\bmoonga\b|\bcoral\b", "Coral", None),
]

# place names -> one standard name (so "Ceylon" and "Sri Lanka" match)
ORIGINS = {
    "kashmir": "Kashmir", "burma": "Burma (Myanmar)", "burmese": "Burma (Myanmar)", "myanmar": "Burma (Myanmar)",
    "ceylon": "Sri Lanka", "sri lanka": "Sri Lanka", "srilanka": "Sri Lanka", "madagascar": "Madagascar",
    "thailand": "Thailand", "siam": "Thailand", "cambodia": "Cambodia", "colombia": "Colombia",
    "zambia": "Zambia", "brazil": "Brazil", "pakistan": "Pakistan", "afghanistan": "Afghanistan",
    "mozambique": "Mozambique", "tanzania": "Tanzania", "australia": "Australia", "nigeria": "Nigeria",
    "kenya": "Kenya", "ethiopia": "Ethiopia", "vietnam": "Vietnam", "india": "India", "russia": "Russia",
    "montana": "USA (Montana)", "bangkok": "Thailand",
}

LABS = ["gia", "igi", "grs", "ssef", "gubelin", "gübelin", "agl", "lotus", "iigj", "gii", "gjepc", "ica"]


def std_origin(text):
    """Return the standard origin name found in a piece of text, or None."""
    t = (text or "").lower()
    for key in sorted(ORIGINS, key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", t):
            return ORIGINS[key]
    return None


def parse_claim(text):
    t = (text or "").lower()
    claim = {"text": text}

    for pattern, variety, colour in VARIETIES:
        m = re.search(pattern, t)
        if m:
            claim["variety"] = {"value": variety, "colour": colour, "said": text[m.start():m.end()]}
            break

    m = re.search(r"\b(un[- ]?heated|non[- ]?heated|no[- ]heat(?:ing)?|not heated|without heat|untreated|"
                  r"heated|heat[- ]treated)\b", t)
    if m:
        said = text[m.start():m.end()]
        heat = "heated" if re.fullmatch(r"heated|heat[- ]treated", said.lower()) else "unheated"
        claim["heat"] = {"value": heat, "said": said, "untreated": "untreated" in said.lower()}

    origin = std_origin(t)
    if origin:
        claim["origin"] = {"value": origin, "said": origin}

    m = re.search(r"(\d+(?:\.\d+)?)\s*(cts?|carats?|ratti|rattis)\b", t)
    if m:
        unit = "ratti" if m.group(2).startswith("ratti") else "ct"
        claim["weight"] = {"value": float(m.group(1)), "unit": unit, "said": text[m.start():m.end()]}

    m = re.search(r"\b(natural|synthetic|lab[- ]?grown|laboratory[- ]grown|lab[- ]created)\b", t)
    if m:
        claim["natural"] = {"value": "natural" if m.group(1) == "natural" else "laboratory_grown",
                            "said": text[m.start():m.end()]}

    for lab in LABS:
        if re.search(rf"\b{lab}\b", t):
            claim["lab"] = {"value": lab.upper().replace("Ü", "U"), "said": lab}
            break

    # a report number must follow the word report/certificate and contain at least one digit
    m = re.search(r"\b(?:report|certificate|cert)\b\.?\s*(?:no\.?|number|#)?\s*[:\-]?\s*([A-Z0-9\-/]*\d[A-Z0-9\-/]{3,})",
                  text or "", re.I)
    if m:
        claim["report_number"] = {"value": m.group(1), "said": m.group(0)}
    return claim
