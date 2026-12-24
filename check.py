"""AstroLaabh report check: read a lab report and produce a clean document.

Examples:
  python check.py reports/agl_9999022.jpg
  python check.py reports/agl_9999022.jpg --claim "Unheated Kashmir Neelam, 20.73 ct"
  python check.py reports/agl_9999021.jpg --second reports/second_report.pdf
  python check.py reports/test_cases/T1_neelam_no_origin.pdf --claim-file reports/test_cases/T1_seller_listing.txt
  python check.py reports/real_listings/9gems_pukhraj_iigj.jpg --lab-record lab_result.pdf
  python check.py report.pdf --claim "..." --no-open

The document is saved in outputs/ and opens in your browser.
Save it as a PDF with Cmd+P -> Save as PDF.
"""
import argparse
import json
import webbrowser
from pathlib import Path

from gemx.claims import parse_claim
from gemx.compare import compare_claim, compare_reports
from gemx.llm import Gemini
from gemx.ingest import load_pages
from gemx.pipeline import add_scan_quality, extract_report
from gemx.render import render

OUT = Path(__file__).parent / "outputs"


def read(path, llm):
    """Reuse an earlier result for the same file if one exists (saves time and free quota)."""
    path = Path(path)
    cached = OUT / f"{path.stem}.json"
    if cached.exists() and cached.stat().st_mtime > path.stat().st_mtime:
        print(f"Using saved reading of {path.name}")
        r = json.loads(cached.read_text())
        if "scan_quality" not in r:          # saved before the scan check existed
            r = add_scan_quality(r, load_pages(path))
            cached.write_text(json.dumps(r, indent=2, ensure_ascii=False))
        return r
    print(f"Reading {path.name} ...")
    r = extract_report(path, llm)
    cached.write_text(json.dumps(r, indent=2, ensure_ascii=False))
    return r


def main():
    ap = argparse.ArgumentParser(description="AstroLaabh gemstone report check")
    ap.add_argument("report", help="PDF or image of the lab report")
    ap.add_argument("--claim", help="the seller's description, in quotes")
    ap.add_argument("--claim-file", help="a .txt file with the seller's description (e.g. copied from a listing)")
    ap.add_argument("--second", help="a second report said to be for the same stone")
    ap.add_argument("--lab-record", help="the lab's own result page for this report number, saved as PDF or screenshot")
    ap.add_argument("--name", help="name for the output document")
    ap.add_argument("--fresh", action="store_true", help="read the report again instead of using a saved reading")
    ap.add_argument("--no-open", action="store_true", help="do not open the document in the browser")
    a = ap.parse_args()

    OUT.mkdir(exist_ok=True)
    llm = Gemini()
    if a.fresh:
        for p in (a.report, a.second, a.lab_record):
            if p and (OUT / f"{Path(p).stem}.json").exists():
                (OUT / f"{Path(p).stem}.json").unlink()

    if a.claim_file:
        a.claim = Path(a.claim_file).read_text(encoding="utf-8").strip()
    first = read(a.report, llm)
    claim = parse_claim(a.claim) if a.claim else None
    claim_rows = compare_claim(first, claim) if claim else None
    if a.second and a.lab_record:
        raise SystemExit("Use either --second or --lab-record, not both.")
    second_path = a.lab_record or a.second
    second = read(second_path, llm) if second_path else None
    report_rows = compare_reports(first, second) if second else None

    doc = render(first, claim, claim_rows, second, report_rows, second_is_lab_record=bool(a.lab_record))
    name = a.name or Path(a.report).stem + ("_vs_" + Path(second_path).stem if second_path else "") \
        + ("_claim" if (a.claim or a.claim_file) else "")
    out = OUT / f"AstroLaabh_check_{name}.html"
    out.write_text(doc, encoding="utf-8")
    print(f"\nDocument saved: {out}")
    if not a.no_open:
        webbrowser.open(out.resolve().as_uri())


if __name__ == "__main__":
    main()
