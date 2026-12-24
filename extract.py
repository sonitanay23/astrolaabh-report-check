"""Extract fields from one or more gemstone lab reports.

Usage:
    python extract.py reports/lotus_3248-4183S.pdf
    python extract.py reports/*.jpg reports/*.pdf
Results are printed and saved to outputs/<file>.json
"""
import json
import sys
from pathlib import Path

from gemx.llm import Gemini
from gemx.pipeline import extract_report
from gemx.verify import FIELDS

OUT = Path(__file__).parent / "outputs"


def show(r):
    print(f"\n=== {r['file']}  ({'lab report' if r['is_lab_report'] else 'NOT a lab report'})")
    for f in FIELDS:
        x = r["fields"][f]
        if x["status"] == "found":
            ev = x["evidence"]
            print(f"  {f:18} {x['value']}")
            print(f"  {'':18} └ p.{ev['page']} \"{ev['quote'][:90]}\" [{ev['match']}]")
        else:
            print(f"  {f:18} UNKNOWN  ({x['reason']})")
    c = r["conclusions"]
    print(f"  -> natural: {c['natural_status']} | weight: {c['weight_value']} {c['weight_unit'] or ''} "
          f"({c['weight_basis']}) | heat: {c['heat_status']} | clarity: {c['clarity_enhancement']}")
    for w in r["warnings"]:
        print(f"  ! {w}")
    print(f"  verify: {r['authenticity']['how_to_verify']}")


def main(paths):
    if not paths:
        sys.exit(__doc__)
    OUT.mkdir(exist_ok=True)
    llm = Gemini()
    print(f"Using model: {llm.model}")
    for i, p in enumerate(paths, 1):
        print(f"\n[{i}/{len(paths)}] Reading {Path(p).name} ...")
        try:
            r = extract_report(p, llm)
        except Exception as e:
            print(f"\n=== {Path(p).name}: FAILED ({e})")
            continue
        (OUT / f"{Path(p).stem}.json").write_text(json.dumps(r, indent=2, ensure_ascii=False))
        show(r)


if __name__ == "__main__":
    main(sys.argv[1:])
