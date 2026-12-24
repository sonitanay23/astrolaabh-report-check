"""Score the tool's saved readings (outputs/*.json) against the hand-made answer key (eval/expected.json).

Usage:
    python evaluate.py            # score whatever has been read so far
    python evaluate.py --run      # first read every report in the answer key (uses AI calls), then score

Prints a table per report and per field, and saves eval/results.md and eval/results.json.
"""
import json
import re
import sys
from pathlib import Path

from gemx.claims import std_origin

ROOT = Path(__file__).parent
OUT = ROOT / "outputs"

# expected heat conclusion for each answer-key treatment wording (written by hand, not by the tool's rules)
HEAT_KEY = {
    "gia_guide.pdf": "not_stated", "agl_9999013.jpg": "not_stated", "agl_9999021.jpg": "no_evidence_of_heating",
    "lotus_3248-4183S.pdf": "no_evidence_of_heating", "igi_sample_2.png": "not_stated",
    "agl_9999022.jpg": "no_evidence_of_heating", "lotus_6293-3651S.pdf": "no_evidence_of_heating",
    "agl_9999017.jpg": "not_stated", "agl_9999018.jpg": "no_evidence_of_heating", "igi_sample_1.jpg": "not_stated",
    "real_listings/9gems_pukhraj_iigj.jpg": "no_evidence_of_heating",
}
LAB_ALIASES = {"AGL": "american gemological", "GIA": "gemological institute of america", "IGI": "international gemological"}
FIELDS = ["lab", "report_number", "date", "variety", "material", "natural", "weight", "weight_basis",
          "heat", "origin"]


def alnum(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def got(r, f):
    x = r["fields"][f]
    return x["value"] if x["status"] == "found" else None


def score_report(exp, r):
    """Return {field: (ok, expected, got)}. A field whose expected value is None must come back unknown."""
    c = r["conclusions"]
    res = {}

    def check(name, expected, actual, same):
        if expected is None:
            res[name] = (actual is None, "unknown", actual or "unknown")
        else:
            res[name] = (actual is not None and same(expected, actual), expected, actual or "unknown")

    lab = got(r, "lab_name")
    check("lab", exp["lab"], lab, lambda e, a: alnum(e.split()[0]) in alnum(a)
          or LAB_ALIASES.get(e.split()[0], "~") in a.lower() or alnum(a) in alnum(e))
    check("report_number", exp["report_number"], got(r, "report_number"), lambda e, a: alnum(e) == alnum(a))
    check("date", exp["date"], got(r, "report_date"), lambda e, a: alnum(e) in alnum(a) or alnum(a) in alnum(e))
    check("variety", exp["variety"], got(r, "variety"), lambda e, a: alnum(e.split()[-1]) in alnum(a))
    check("material", exp["material"], got(r, "material"), lambda e, a: alnum(e) in alnum(a))
    natural = None if c["natural_status"] == "not_stated" else c["natural_status"]
    check("natural", exp["natural_status"] and exp["natural_status"].lower(), natural, lambda e, a: e == a)
    check("weight", exp["weight_value"], c["weight_value"], lambda e, a: abs(e - a) < 0.006)
    basis = {"as_reported_by_lab": "measured"}.get(c["weight_basis"], c["weight_basis"])
    check("weight_basis", exp["weight_basis"], basis, lambda e, a: e == a)
    heat_expected = HEAT_KEY.get(exp["file"])
    res["heat"] = (c["heat_status"] == heat_expected, heat_expected, c["heat_status"])
    origin = got(r, "origin")
    check("origin", exp["origin"], origin, lambda e, a: std_origin(e) == std_origin(a))
    return res


def main():
    key = json.loads((ROOT / "eval" / "expected.json").read_text())["reports"]
    if "--run" in sys.argv:
        from gemx.llm import Gemini
        from gemx.pipeline import extract_report
        llm = Gemini()
        for exp in key:
            path = ROOT / "reports" / exp["file"]
            saved = OUT / f"{path.stem}.json"
            if saved.exists() and saved.stat().st_mtime > path.stat().st_mtime and "--fresh" not in sys.argv:
                continue
            print(f"Reading {exp['file']} ...")
            r = extract_report(path, llm)
            OUT.mkdir(exist_ok=True)
            saved.write_text(json.dumps(r, indent=2, ensure_ascii=False))

    rows, per_field, scored = [], {f: [0, 0] for f in FIELDS}, []
    for exp in key:
        saved = OUT / f"{Path(exp['file']).stem}.json"
        if not saved.exists():
            rows.append(f"| {exp['file']} | {exp['split']} | not read yet | |")
            continue
        r = json.loads(saved.read_text())
        res = score_report(exp, r)
        ok = sum(v[0] for v in res.values())
        misses = "; ".join(f"{f}: expected {e}, got {g}" for f, (o, e, g) in res.items() if not o) or "all correct"
        rows.append(f"| {exp['file']} | {exp['split']} | {ok}/{len(res)} | {misses} |")
        for f, (o, _, _) in res.items():
            per_field[f][0] += o
            per_field[f][1] += 1
        scored.append({"file": exp["file"], "split": exp["split"], "correct": ok, "total": len(res),
                       "fields": {f: {"ok": o, "expected": e, "got": g} for f, (o, e, g) in res.items()},
                       "models": sorted({u["model"] for u in r.get("usage", [])})})

    def total(split=None):
        s = [x for x in scored if split is None or x["split"] == split]
        c, t = sum(x["correct"] for x in s), sum(x["total"] for x in s)
        return f"{c}/{t} = {100 * c / t:.0f}%" if t else "no reports scored"

    lines = ["# Extraction accuracy", "",
             f"Reports scored: {len(scored)} of {len(key)}", "",
             f"- All scored fields: **{total()}**",
             f"- Development set (seen while building): {total('dev')}",
             f"- Held-out set (never used while building): {total('holdout')}", "",
             "| Report | Set | Fields correct | Misses |", "|---|---|---|---|", *rows, "",
             "| Field | Correct |", "|---|---|",
             *[f"| {f} | {c}/{t} |" for f, (c, t) in per_field.items() if t]]
    text = "\n".join(lines)
    print(text)
    (ROOT / "eval" / "results.md").write_text(text + "\n")
    (ROOT / "eval" / "results.json").write_text(json.dumps(scored, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
