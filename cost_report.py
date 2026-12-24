"""Cost report, built from the token counts saved in every reading (outputs/*.json).

Usage:  python cost_report.py
Writes eval/cost_report.md
"""
import json
import statistics as stats
from pathlib import Path

from gemx.costs import PRICES_2026, PRICES_2027, PROVIDERS, cost_of

ROOT = Path(__file__).parent
USD_INR = 96            # rounded; about 95-96 in Dec 2026 (check before quoting)
PHOTO_SHARE = 0.8       # assumption: most customers send phone photos / WhatsApp images, not PDFs
EXTRA_DOCS = 0.30       # assumption: 30% of checks also read a second report or a lab record
RETRY_OVERHEAD = 0.20   # assumption: re-reads, failed calls, unclear scans re-uploaded
LITE = {"gemini-3.6-flash": (0.30, 2.50), "gemini-3.7-flash": (0.30, 2.50), "gemini-3.8-flash": (0.30, 2.50)}


def load():
    rows = []
    for f in sorted((ROOT / "outputs").glob("*.json")):
        r = json.loads(f.read_text())
        if "usage" not in r or not r["usage"]:
            continue
        kind = "PDF" if r["file"].lower().endswith(".pdf") else "Photo"
        rows.append({"file": r["file"], "kind": kind, "usage": r["usage"],
                     "c26": cost_of(r["usage"], PRICES_2026), "c27": cost_of(r["usage"], PRICES_2027),
                     "lite": cost_of(r["usage"], LITE)})
    return rows


def money(usd):
    return f"${usd:,.2f} (₹{usd * USD_INR:,.0f})"


def main():
    rows = load()
    if not rows:
        raise SystemExit("No readings found in outputs/. Run evaluate.py --run first.")
    by = {k: [r for r in rows if r["kind"] == k] for k in ("PDF", "Photo")}
    avg = {k: {p: stats.mean(r[p]["usd"] for r in v) for p in ("c26", "c27", "lite")} for k, v in by.items() if v}
    mix = {p: PHOTO_SHARE * avg["Photo"][p] + (1 - PHOTO_SHARE) * avg["PDF"][p] for p in ("c26", "c27", "lite")}
    factor = (1 + EXTRA_DOCS) * (1 + RETRY_OVERHEAD)
    worst = max(r["c27"]["usd"] for r in rows)

    lines = ["# Cost estimate", "",
             "Measured from real runs: every AI call saved its token counts. Prices: Google AI Studio "
             "(paid Standard tier), checked 24 Dec 2026. The Flash models used here cost $0.75 per million input "
             "and $3.75 per million output tokens through 2026, and **double to $1.50 / $7.50 on 1 January 2027**. "
             f"Rupee figures at ₹{USD_INR} per US dollar.", "",
             "## Per report (measured)", "",
             "| Report | Type | AI calls | Input tokens | Output tokens | Cost 2026 | Cost 2027 |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['file']} | {r['kind']} | {r['c27']['calls']} | {r['c27']['input_tokens']:,} | "
                     f"{r['c27']['output_tokens']:,} | ${r['c26']['usd']:.4f} | ${r['c27']['usd']:.4f} |")
    lines += ["", "| Type | Reports | Average cost 2026 | Average cost 2027 |", "|---|---|---|---|"]
    for k, v in by.items():
        if v:
            lines.append(f"| {k} | {len(v)} | ${avg[k]['c26']:.4f} | ${avg[k]['c27']:.4f} |")
    lines += ["",
              "Comparing a seller's description, comparing two readings and writing the document cost nothing: "
              "they are plain code rules, not AI calls.", "",
              "## 1,000 reports a month (2027 prices)", "",
              f"Assumptions: {int(PHOTO_SHARE * 100)}% photos, {int(EXTRA_DOCS * 100)}% of checks read a second "
              f"document (second report or lab record), {int(RETRY_OVERHEAD * 100)}% extra for retries and re-uploads.", "",
              "| Scenario | Per month |", "|---|---|",
              f"| One reading per report, no extras | {money(1000 * mix['c27'])} |",
              f"| **Realistic (with second documents and retries)** | **{money(1000 * mix['c27'] * factor)}** |",
              f"| Cautious (every report as costly as the most expensive one seen) | {money(1000 * worst * factor)} |",
              f"| Realistic, using the Batch API (half price, results within hours) | {money(1000 * mix['c27'] * factor / 2)} |",
              f"| Realistic, at today's 2026 prices | {money(1000 * mix['c26'] * factor)} |",
              f"| Realistic, with Flash-Lite instead of Flash (accuracy NOT yet tested) | {money(1000 * mix['lite'] * factor)} |",
              f"| 10,000 reports a month, realistic | {money(10000 * mix['c27'] * factor)} |", "",
              "## What this means", "",
              f"- The AI costs about **{money(mix['c27'] * factor)} per check**, so the AI bill stays small "
              "even at thousands of checks a month.",
              "- The real cost is **people's time**: confirming a report on the lab's website takes a few minutes "
              "per report and cannot be automated for most labs. Assuming 3-5 minutes per lookup, 1,000 reports "
              "is roughly 50-80 hours of work a month, which costs far more than the AI.",
              "- Not included: hosting the app (a small server), and the GIA Report Results API if AstroLaabh "
              "subscribes (paid; pricing on request through a GIA lab account).",
              "- Use the **paid** tier for customer reports: Google's free tier may use submitted content to "
              "improve its products; the paid tier does not.",
              "- Cheaper option to test next: Flash-Lite at roughly a quarter of the cost, but only after re-running "
              "the evaluation to check accuracy holds, especially on photos."]
    # other providers: same measured token counts, mixed photos/PDFs, realistic extras
    tin = PHOTO_SHARE * stats.mean(r["c27"]["input_tokens"] for r in by["Photo"]) + \
        (1 - PHOTO_SHARE) * stats.mean(r["c27"]["input_tokens"] for r in by["PDF"])
    tout = PHOTO_SHARE * stats.mean(r["c27"]["output_tokens"] for r in by["Photo"]) + \
        (1 - PHOTO_SHARE) * stats.mean(r["c27"]["output_tokens"] for r in by["PDF"])
    lines += ["", "## If AstroLaabh used Anthropic, OpenAI or xAI (Grok) instead (estimate)", "",
              "This project ran on Google Gemini because it has a free tier, which suits an assignment. "
              "In production AstroLaabh would likely use a paid provider; the tool only needs a small change "
              "in one file (gemx/llm.py) to switch. Estimates below reuse this project's measured token counts "
              f"(about {tin:,.0f} input and {tout:,.0f} output tokens per report, mixed photos and PDFs) "
              "with the same realistic extras.", "",
              "| Company | Model | Price per 1M tokens (in / out) | Per check | 1,000 reports a month | With batch discount |",
              "|---|---|---|---|---|---|"]
    for prov, model, pin, pout, boff, used in PROVIDERS:
        per = (tin * pin + tout * pout) / 1e6 * factor
        name = f"{model} (used in this project)" if used else model
        lines.append(f"| {prov} | {name} | ${pin:.2f} / ${pout:.2f} | ${per:.4f} | {money(1000 * per)} | "
                     f"{money(1000 * per * (1 - boff))} ({boff:.0%} off) |")
    lines += ["", "Caveats: each provider counts tokens differently, especially for images, and models that "
              "'think' before answering produce extra output tokens. Treat these as estimates (they could be "
              "off by up to about 50%) until the evaluation is re-run on the chosen model. A cheaper model is "
              "only worth it if it keeps the 0 unsafe errors result on the held-out reports."]
    text = "\n".join(lines)
    (ROOT / "eval").mkdir(exist_ok=True)
    (ROOT / "eval" / "cost_report.md").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
