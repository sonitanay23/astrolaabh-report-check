import re
"""Compare a report with a seller's claim, or with a second report. Plain rules only.

Every row says: what was claimed, what the report says (with its quote), a status,
a plain-language explanation, and the next action.
Status is one of:
  match        the report supports the claim
  conflict     the report says something different
  unconfirmed  the report does not say, so the claim cannot be confirmed
"""
from .claims import std_origin

WEIGHT_TOLERANCE_CT = 0.02     # rounding differences between labs
RATTI_NOTE = ("Ratti is not a fixed unit. Sellers use different conversions "
              "(about 0.91 ct is common, but others are used), so it cannot be compared exactly.")


def _f(result, name):
    x = result["fields"][name]
    return (x["value"], x["evidence"]) if x["status"] == "found" else (None, None)


def _row(topic, claim, report, evidence, status, explain, action=None):
    return {"topic": topic, "claim": claim, "report": report, "evidence": evidence,
            "status": status, "explain": explain, "action": action}


TOPIC_FIELD = {"Weight": "weight", "Report number": "report_number"}


def _unclear(rows, *results):
    """A match or conflict on a value read from an unclear photo is not reliable: mark it not confirmed."""
    for r in rows:
        field = TOPIC_FIELD.get(r["topic"])
        if not field or r["status"] not in ("match", "conflict"):
            continue
        if any(res and res["fields"][field].get("needs_confirmation") for res in results):
            was = "matches" if r["status"] == "match" else "does not match"
            r["status"] = "unconfirmed"
            r["tag"] = "Not confirmed, scan unclear"
            r["explain"] = (f"The scan is unclear, so this may be misread. As read, it {was}. "
                            "Confirm it from a clear photo or the original PDF.")
            r["action"] = "Ask the seller for a clearer photo or the original PDF of the report."
    return rows


def compare_claim(result, claim):
    rows = []
    c = result["conclusions"]

    if "variety" in claim:
        want = claim["variety"]
        variety, ev = _f(result, "variety")
        if not variety:
            rows.append(_row("Gemstone", want["said"], None, None, "unconfirmed",
                             "The report does not clearly name the gemstone.", "Ask for a clearer copy of the report."))
        elif want["value"].lower().split()[0] in variety.lower():
            explain = f"The report identifies it as {variety}."
            if want.get("colour"):
                explain += f" Colour ({want['colour']}) is not checked by this tool; compare with the report photo."
            rows.append(_row("Gemstone", want["said"], variety, ev, "match", explain))
        else:
            rows.append(_row("Gemstone", want["said"], variety, ev, "conflict",
                             f"The seller says {want['value']}, but the report says {variety}.",
                             "Do not accept the stone until the seller explains the difference."))

    if "natural" in claim:
        want = claim["natural"]
        _, ev = _f(result, "identity_statement")
        got = c["natural_status"]
        if got == "not_stated":
            rows.append(_row("Natural or lab-grown", want["said"], None, None, "unconfirmed",
                             "The report does not state whether the stone is natural or lab-grown.",
                             "Ask for a report that states natural or synthetic."))
        else:
            label = {"natural": "natural", "composite": "a composite (glass-filled) stone"}.get(got, "laboratory-grown")
            rows.append(_row("Natural or lab-grown", want["said"], label, ev,
                             "match" if got == want["value"] else "conflict",
                             f"The report says the stone is {label}."
                             if got == want["value"] else f"The seller says {want['said']}, the report says {label}.",
                             None if got == want["value"] else "Do not accept the stone; this is a serious mismatch."))

    if "heat" in claim:
        want = claim["heat"]
        treatment, ev = _f(result, "treatment")
        got = c["heat_status"]
        if got == "not_stated":
            rows.append(_row("Heat treatment", want["said"], treatment, ev, "unconfirmed",
                             "The report gives no conclusion about heating. A natural stone can still be heated, "
                             "so 'natural' on a report is not the same as 'unheated'.",
                             "Ask for a report with a heat/treatment statement before selling it as "
                             + ("unheated." if want["value"] == "unheated" else "heated.")))
        elif want["value"] == "unheated" and got == "no_evidence_of_heating":
            rows.append(_row("Heat treatment", want["said"], treatment, ev, "match",
                             "The lab found no evidence of heating. (Labs state this as an opinion, "
                             "not a guarantee.)"))
        elif want["value"] == "heated" and got == "heated":
            rows.append(_row("Heat treatment", want["said"], treatment, ev, "match", "The report confirms heating."))
        else:
            rows.append(_row("Heat treatment", want["said"], treatment, ev, "conflict",
                             f"The seller says {want['said']}, but the report says: {treatment}.",
                             "Do not use the seller's wording. Describe the stone as the report does."))
        if want.get("untreated") and c["clarity_enhancement"] == "clarity_enhanced":
            rows.append(_row("Other treatments", "untreated", treatment, ev, "conflict",
                             "The seller says untreated, but the report notes clarity enhancement.",
                             "Describe the stone as clarity enhanced."))

    # Glass-filled and composite stones are common in the ruby market and sell far below natural ruby.
    # Flag them whatever the seller claimed.
    treatment_text, tev = _f(result, "treatment")
    ident_text, iev = _f(result, "identity_statement")
    glassy = re.search(r"glass[- ]fill|lead[- ]glass|composite", f"{treatment_text or ''} {ident_text or ''}", re.I)
    if glassy and not any(r["topic"] == "Other treatments" for r in rows):
        rows.append(_row("Glass filling", claim.get("heat", {}).get("said") or "not mentioned",
                         treatment_text or ident_text, tev or iev, "conflict",
                         "The report says the stone is glass-filled or a composite. These are worth far less "
                         "than a natural, untreated stone.",
                         "Describe the stone exactly as the report does, and price it as a treated stone."))

    if "origin" in claim:
        want = claim["origin"]["value"]
        origin, ev = _f(result, "origin")
        got = std_origin(origin) if origin else None
        mentions = any("kashmir" in (t or "").lower() for t in result.get("transcripts", {}).values())
        if not origin:
            explain = "The report gives no country of origin, so the origin claim cannot be confirmed."
            if want == "Kashmir" and mentions:
                explain += " The word 'Kashmir' appears in the document, but not as its origin conclusion."
            rows.append(_row("Origin", claim["origin"]["said"], None, None, "unconfirmed", explain,
                             "Origin needs a report from a lab that issues origin opinions (e.g. GIA origin report, "
                             "GRS, SSEF, Gübelin). Do not advertise the origin until then."))
        elif got == want:
            rows.append(_row("Origin", claim["origin"]["said"], origin, ev, "match",
                             f"The report's origin opinion is {origin}."))
        else:
            explain = f"The seller says {want}, but the report's origin opinion is {origin}."
            if want == "Kashmir" and mentions:
                explain += (" The report mentions Kashmir only as background (for example a region of Pakistan). "
                            "That is not the same as a 'Kashmir sapphire' origin in the trade.")
            rows.append(_row("Origin", claim["origin"]["said"], origin, ev, "conflict", explain,
                             "Use the report's origin only. Ask the seller why they claimed a different one."))

    if "weight" in claim:
        want = claim["weight"]
        weight, ev = _f(result, "weight")
        if c["weight_value"] is None:
            rows.append(_row("Weight", want["said"], None, None, "unconfirmed",
                             "The report's weight could not be read.", "Ask for a clearer copy or weigh the stone."))
        elif want["unit"] == "ratti":
            rows.append(_row("Weight", want["said"], weight, ev, "unconfirmed",
                             f"The report gives {c['weight_value']} {c['weight_unit']}. {RATTI_NOTE}",
                             "Agree the weight in carats with the seller."))
        else:
            diff = abs(want["value"] - c["weight_value"])
            ok = diff <= WEIGHT_TOLERANCE_CT
            explain = (f"The report gives {c['weight_value']} ct." if ok else
                       f"The seller says {want['value']} ct, the report gives {c['weight_value']} ct "
                       f"(a difference of {diff:.2f} ct).")
            action = None if ok else "Weigh the stone. A different weight can mean a different stone or a re-cut."
            if c["weight_basis"] == "stated_by_client":
                explain += " Note: this weight was stated by the client, not measured by the lab."
                action = "Weigh the stone yourself; the lab did not measure it."
            rows.append(_row("Weight", want["said"], weight, ev, "match" if ok else "conflict", explain, action))

    if "lab" in claim:
        lab, ev = _f(result, "lab_name")
        want = claim["lab"]["value"]
        names = {"GIA": "gemological institute of america", "AGL": "american gemological", "IGI": "international gemological"}
        ok = bool(lab) and (want.lower() in lab.lower() or names.get(want, "~") in lab.lower())
        rows.append(_row("Laboratory", claim["lab"]["said"], lab, ev, "match" if ok else ("conflict" if lab else "unconfirmed"),
                         f"The report was issued by {lab}." if ok else
                         (f"The seller names {want}, but the report is from {lab}." if lab else "The lab name could not be read."),
                         None if ok else "Ask the seller for the report they referred to."))

    if "report_number" in claim:
        num, ev = _f(result, "report_number")
        want = claim["report_number"]["value"]
        ok = bool(num) and want.replace("-", "").lower() in num.replace("-", "").lower()
        rows.append(_row("Report number", want, num, ev, "match" if ok else ("conflict" if num else "unconfirmed"),
                         "The report number matches." if ok else
                         (f"The seller quotes {want}, the document shows {num}." if num else "The report number could not be read."),
                         None if ok else "Check that this report belongs to this stone."))
    return _unclear(rows, result)


def compare_reports(a, b):
    """Two reports that are said to be for the same stone."""
    rows = []
    for topic, field in [("Gemstone", "variety"), ("Laboratory", "lab_name"), ("Report number", "report_number")]:
        va, ea = _f(a, field)
        vb, eb = _f(b, field)
        if field == "report_number" or field == "lab_name":
            rows.append(_row(topic, va, vb, eb, "note", "Shown for reference."))
            continue
        if va and vb:
            same = va.lower().split()[0] in vb.lower() or vb.lower().split()[0] in va.lower()
            rows.append(_row(topic, va, vb, eb, "match" if same else "conflict",
                             "Both reports name the same gemstone." if same else "The reports name different gemstones.",
                             None if same else "These may not be the same stone. Do not proceed."))

    wa, wb = a["conclusions"]["weight_value"], b["conclusions"]["weight_value"]
    _, eb = _f(b, "weight")
    if wa is not None and wb is not None:
        diff = abs(wa - wb)
        ok = diff <= WEIGHT_TOLERANCE_CT
        rows.append(_row("Weight", f"{wa} ct", f"{wb} ct", eb, "match" if ok else "conflict",
                         "Both reports give the same weight." if ok else
                         f"The weights differ by {diff:.2f} ct. A stone does not change weight unless it is re-cut, "
                         "so these may be different stones, or one figure is wrong.",
                         None if ok else "Weigh the stone and check both report numbers on the labs' websites."))
    else:
        rows.append(_row("Weight", wa, wb, eb, "unconfirmed", "One of the reports has no readable weight.",
                         "Ask for clearer copies."))

    ha, hb = a["conclusions"]["heat_status"], b["conclusions"]["heat_status"]
    _, eb = _f(b, "treatment")
    pretty = {"no_evidence_of_heating": "no evidence of heating", "heated": "heated", "not_stated": "not stated"}
    if "not_stated" in (ha, hb):
        rows.append(_row("Heat treatment", pretty[ha], pretty[hb], eb, "unconfirmed" if ha != hb else "note",
                         "At least one report gives no heat conclusion, so the two cannot be fully compared.",
                         "Rely on the report that includes a treatment statement."))
    else:
        rows.append(_row("Heat treatment", pretty[ha], pretty[hb], eb, "match" if ha == hb else "conflict",
                         "Both reports agree on heating." if ha == hb else "The reports disagree about heating.",
                         None if ha == hb else "Send the stone to a third lab before selling it."))

    oa, _ = _f(a, "origin")
    ob, eb = _f(b, "origin")
    if oa and ob:
        same = std_origin(oa) == std_origin(ob)
        rows.append(_row("Origin", oa, ob, eb, "match" if same else "conflict",
                         "Both reports give the same origin." if same else
                         "Labs can disagree on origin; it is an opinion, not a measurement.",
                         None if same else "Do not advertise an origin until this is resolved."))
    elif oa or ob:
        rows.append(_row("Origin", oa, ob, eb, "unconfirmed", "Only one report gives an origin.",
                         "Treat the origin as one lab's opinion."))
    return _unclear(rows, a, b)


def summarise(rows):
    counts = {s: sum(r["status"] == s for r in rows) for s in ("match", "conflict", "unconfirmed")}
    if counts["conflict"]:
        verdict = "Do not proceed yet: the report contradicts part of the claim."
    elif counts["unconfirmed"]:
        verdict = "Proceed with care: part of the claim is not supported by the report."
    elif rows:
        verdict = "The report supports everything that was checked."
    else:
        verdict = "Nothing to compare. Add a seller claim or a second report."
    return counts, verdict
