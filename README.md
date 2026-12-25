# AstroLaabh Report Check (Part 1)

A tool that reads a gemstone lab report (PDF or phone photo), pulls out the key facts with the exact
words and page they came from, and compares them against a seller's description, a second report,
or the lab's own online record. The result is a one-page AstroLaabh document showing what matches,
what conflicts and what the report simply doesn't say.

> **This tool reads what a report says. It does not prove a report or a stone is genuine.**
> Authenticity needs the lab's own record (the tool gives the link and report number for that) and,
> for the stone itself, a gemmologist.

**Try it online:** https://astrolaabh-report-check.streamlit.app (no files needed: switch on *Try it with a sample*).
The public site allows 30 new readings a day so the free AI quota isn't used up; samples don't count.

---

## What it extracts

For each field: the value, the page, and the exact quote from the report.

| Field | Notes |
|---|---|
| Lab, report number, date | |
| Stone (species), variety | e.g. Sapphire / Blue sapphire (Neelam) |
| Natural or lab-grown | "Natural" is **not** read as "untreated" |
| Weight | Flags weight "stated by client" or "approximate" |
| Treatment | Heat and clarity enhancement, each: none found / present / **not stated** |
| Origin | Only a stated lab conclusion counts. Place names in background text do not |

Anything the report doesn't state is shown as **Unknown**, never guessed.

## How it works: the AI proposes, code verifies

1. **Read:** PDF text is read directly (PyMuPDF). Photos and scans are copied word for word by
   Gemini, which marks unreadable parts as `[illegible]`.
2. **Extract:** Gemini returns each field with a quote from the report (JSON).
3. **Verify (plain code, no AI):** every quote must actually appear in the report text, and the value
   must appear inside its quote. Origin is only accepted from an origin label or conclusion.
   Anything that fails is set to Unknown with the reason.
4. **Interpret (plain code):** fixed rules decide heat/clarity status, weight basis and natural/lab-grown.
5. **Compare (plain code):** the seller's description or second report is compared field by field.
   No AI is involved in deciding match or conflict.
6. **Lab check:** the tool names the lab's verification page, the report number and any PIN, and
   says whether the check can be automatic (most labs use CAPTCHAs, so it is manual).

## Setup (Mac, about 5 minutes)

Needs Python 3.10+ and a free Gemini API key from https://aistudio.google.com/apikey

```bash
cd astrolaabh
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# save the key privately (it is typed, not shown, and never committed)
read -s KEY && echo "GEMINI_API_KEY=$KEY" > .env && unset KEY
python list_models.py        # finds a Gemini model your key can use and saves it to .env
```

## Use it

**Web app (recommended)**

```bash
streamlit run app.py         # opens http://localhost:8501
```

Three modes:
- **Seller's description against the report:** paste the listing text, upload the report.
- **Two reports for the same stone:** upload both.
- **Seller's report against the lab's own record:** upload the report and a saved copy of the
  lab's verification page.

The **AI models & cost** tab shows measured speed and tokens, and the estimated cost on Gemini,
Anthropic, OpenAI and xAI (Grok) for any monthly volume.

**Command line**

```bash
python extract.py reports/lotus_3248-4183S.pdf
python check.py reports/real_listings/9gems_pukhraj_iigj.jpg --claim-file reports/real_listings/9gems_pukhraj_listing.txt
python check.py reports/test_cases/T2a_ruby_first.png --second reports/test_cases/T2b_ruby_second.pdf
```

## Test cases asked for in the brief

| Case | Files | What the tool shows |
|---|---|---|
| T1: Kashmir claimed, report has no origin | `T1_neelam_no_origin.pdf` + `T1_seller_listing.txt` | Origin: unconfirmed, report states no origin |
| T2: Two reports, different weights | `T2a_ruby_first.png` + `T2b_ruby_second.pdf` | Weight conflict (10.90 vs 10.70 ct), heat conflict |
| T3: Sold as unheated, report has no treatment statement | `T1_neelam_no_origin.pdf` + "Natural unheated Blue Sapphire" | Heat: not stated ("natural" ≠ unheated) |
| T4: Unclear scan | `T4_blurry_scan.jpg` | "Need a clearer scan": report number, date and weight marked *needs confirmation* (see below) |
| Real listing | `9gems_pukhraj_iigj.jpg` + listing | "Unheated" matches; claimed Sri Lanka origin is not on the report |

The `T*` files are synthetic, made by `make_test_cases.py` for a fictional lab, and watermarked
"SYNTHETIC TEST DOCUMENT - NOT A REAL LAB REPORT".

### What the unclear-scan test found, and the fix

On the first run, the AI read the blurry T4 photo and **misread two digits without flagging them**:
report number STL-**16**-2001 (actual STL-26-2001) and date 20**24** (actual 2026). Weight, stone,
heat and origin were correct. The quote check did not catch it, because for photos the AI also
produces the text the quotes are checked against.

Fix (`gemx/quality.py`, plain code, no extra AI cost): every photo is scored for sharpness and contrast
before reading. Real reports scored 59–154 sharpness and 134–255 contrast; T4 scored 13 and 41. Below 40 / 80
the scan is treated as unclear:
- the document opens with **"Need a clearer scan before deciding"**;
- report number, date and weight are marked *needs confirmation*;
- any match or conflict on those values becomes *not confirmed, scan unclear*, so a misread digit
  can't produce a false "does not match" (or a false "matches").

Limit: a photo that is sharp overall can still have one smudged digit; the lab lookup remains the final check.

## Evaluation

The 11 real sample reports used for the evaluation are **not included in this repository**, because they
belong to the labs and sellers that published them (public sample reports from GIA, AGL, IGI and Lotus,
and one public seller listing). The answer key (`eval/expected.json`) and the results are included.
To re-run, place the files in `reports/` with the names listed in `eval/expected.json`.

```bash
python evaluate.py           # scores saved readings against eval/expected.json
python evaluate.py --run     # reads any report not yet read, then scores
```

11 hand-labelled reports (GIA, IGI, AGL, Lotus, IIGJ), split into a development set and a held-out
set that was not used while building the prompts and rules.

| | Correct | Unsafe errors* |
|---|---|---|
| All fields | 110 / 110 (after the fix below) | 0 |
| Held-out only, first try | 49 / 50 (98%) | 0 |

\*An unsafe error is a wrong value stated confidently, e.g. "unheated" when the report doesn't say so.
The one held-out miss (AGL 9999018, heat) returned "not stated" instead of "no evidence of heating", a safe miss:
AGL writes "Standard: None" for no heating. On 25 Dec 2026 that rule was added, together with common Indian
certificate wording ("Heated: No", "Treatment: None", "Untreated", glass-filled stones, and weights printed in both
carats and ratti). Because the fix came after seeing the miss, **49 / 50 remains the honest held-out score.**

Full results: `eval/results.md`

## Cost

```bash
python cost_report.py        # writes eval/cost_report.md
```

Measured on Gemini 3.6 Flash at its 1 Jan 2027 price ($1.50 / $7.50 per 1M tokens):
about **$0.015 per check**, or **about $15 (₹1,460) for 1,000 reports a month**, including second
documents and retries. The batch API halves this. Estimates for Anthropic, OpenAI and Grok are in the
report and the app (prices checked 24 Dec 2026). The bigger cost is human time for lab verification,
about 3–5 minutes a report.

## Hosting it (Streamlit Community Cloud, free)

1. At https://share.streamlit.io sign in with GitHub, click **Create app**, pick this repo, branch `main`,
   file `app.py`.
2. Under **Advanced settings → Secrets** add:
   ```toml
   GEMINI_API_KEY = "your key"
   DAILY_LIMIT = "30"
   ```
3. Deploy. The key stays in Streamlit's secrets, never in the code.

## Limitations

- Extraction is not authenticity verification: a forged report can be read perfectly.
- Lab online checks are mostly manual (CAPTCHAs). GIA offers an API with a lab account.
- Tested on 11 reports; more labs and languages are needed before production.
- Only Gemini was run. Other providers' costs are estimates until the test set is re-run on them.
- The Gemini free tier may use inputs to improve Google's products; production should use the paid tier.

## Project layout

```
app.py              web app (Streamlit)
check.py            command line: report vs claim / second report / lab record
extract.py          command line: read reports, print fields
evaluate.py         accuracy against eval/expected.json
cost_report.py      cost per report and per month
make_test_cases.py  builds the synthetic test reports
list_models.py      picks a working Gemini model
gemx/
  ingest.py         PDF/photo loading
  llm.py            Gemini calls, prompts, retries, token and time logging
  verify.py         quote and value checks
  rules.py          heat, clarity, weight, natural rules
  claims.py         reads a seller's description
  compare.py        claim/report comparisons
  labs.py           lab verification links and instructions
  render.py         the AstroLaabh document
  costs.py          prices for all providers
  quality.py        scan sharpness/contrast check
eval/               answer key and results
reports/test_cases/ synthetic test reports (fictional lab)
samples_cache/      saved readings of the test reports, so the online samples need no AI call
```
