"""AstroLaabh Report Check: the web app.

Start it with:   streamlit run app.py
It opens in your browser. Upload a report, paste the seller's description, click Check.
"""
import base64
import hashlib
import json
import os
from datetime import date
from pathlib import Path

import streamlit as st

from gemx.claims import parse_claim
from gemx.compare import compare_claim, compare_reports
from gemx.costs import PROVIDERS, USD_INR, cost_of, per_check
from gemx.card import report_card
from gemx.render import render
from gemx.rules import interpret

ROOT = Path(__file__).parent
UPLOADS = ROOT / "uploads"
CACHE = ROOT / "outputs" / "cache"
TYPES = ["pdf", "jpg", "jpeg", "png", "webp"]
SAMPLE_CACHE = ROOT / "samples_cache"    # saved readings of the sample files: instant, no AI call

# On the hosted site the key and limit come from Streamlit's secrets; locally from .env
try:
    for _k in ("GEMINI_API_KEY", "GEMINI_MODEL", "DAILY_LIMIT"):
        if _k in st.secrets and not os.environ.get(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:
    pass
# Only set on the public site: caps new AI readings per day so the free quota can't be used up
DAILY_LIMIT = int(os.environ["DAILY_LIMIT"]) if os.environ.get("DAILY_LIMIT") else None
USAGE_FILE = ROOT / "outputs" / "daily_usage.json"

T = "reports/test_cases/"
SAMPLES = {
    "Kashmir claimed, report gives no origin (T1)": ("claim", T + "T1_neelam_no_origin.pdf", T + "T1_seller_listing.txt"),
    "Two reports for one ruby, different weights (T2)": ("second", T + "T2a_ruby_first.png", T + "T2b_ruby_second.pdf"),
    "Sold as unheated, report gives no treatment statement (T3)": ("claim", T + "T1_neelam_no_origin.pdf",
                                      "Natural unheated Blue Sapphire (Neelam), 5.21 ct, lab certified"),
    "Blurry photo of a report (T4)": ("claim", T + "T4_blurry_scan.jpg",
                                      "Natural Ruby 10.90 ct, unheated, Burma, report STL-26-2001"),
}


class SampleFile:
    """A file from the repo that behaves like an upload."""
    def __init__(self, rel):
        self.name = Path(rel).name
        self._data = (ROOT / rel).read_bytes()

    def getvalue(self):
        return self._data


class LimitReached(Exception):
    """The daily cap on new AI readings for the public site."""


def used_today():
    try:
        return json.loads(USAGE_FILE.read_text()).get(str(date.today()), 0)
    except Exception:
        return 0


def count_reading():
    USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
    USAGE_FILE.write_text(json.dumps({str(date.today()): used_today() + 1}))

st.set_page_config(page_title="AstroLaabh · Report Check", page_icon="◆", layout="centered")
st.markdown("""
<style>
  .block-container { max-width: 820px; padding-top: 4.5rem; }
  .brand { text-align: center; margin-bottom: 1.5rem; }
  .brand h1 { font: 500 2.1rem/1 Georgia, serif; letter-spacing: .32em; margin: 0; padding: 0; }
  .brand .rule { width: 56px; height: 1px; background: #b08d57; margin: 14px auto 10px; }
  .brand p { color: #8a8378; font-size: .8rem; letter-spacing: .12em; text-transform: uppercase; margin: 0; }
  .hint { color: #8a8378; font-size: .85rem; }
</style>
<div class="brand"><h1>ASTROLAABH</h1><div class="rule"></div><p>Gemstone report check</p></div>
""", unsafe_allow_html=True)


@st.cache_resource
def get_llm():
    from gemx.llm import Gemini
    return Gemini()


def read_upload(upload, status):
    """Save the upload, then read it with the AI (or reuse an earlier reading of the same file)."""
    data = upload.getvalue()
    digest = hashlib.sha256(data).hexdigest()[:16]
    cached = CACHE / f"{digest}.json"
    if not cached.exists() and (SAMPLE_CACHE / f"{digest}.json").exists():
        cached = SAMPLE_CACHE / f"{digest}.json"
    UPLOADS.mkdir(exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    path = UPLOADS / f"{digest}_{Path(upload.name).name}"
    if not path.exists():
        path.write_bytes(data)
    if cached.exists():
        status.write(f"Using the saved reading of {upload.name}")
        r = json.loads(cached.read_text())
        r["conclusions"] = {**r.get("conclusions", {}), **interpret(r["fields"])}
        if "scan_quality" not in r:          # saved before the scan check existed
            from gemx.ingest import load_pages
            from gemx.pipeline import add_scan_quality
            r = add_scan_quality(r, load_pages(path))
            cached.write_text(json.dumps(r, indent=2, ensure_ascii=False))
        return r, True
    if DAILY_LIMIT is not None and used_today() >= DAILY_LIMIT:
        raise LimitReached(f"Today's {DAILY_LIMIT} free checks have been used up. This prototype runs on a free AI "
                           "plan, so it reads a limited number of new reports each day. Switch on **Try it with a "
                           "sample** above to see a full check right away, or come back tomorrow.")
    from gemx.pipeline import extract_report
    status.write(f"Reading {upload.name} …")
    result = extract_report(path, get_llm())
    count_reading()
    result["file"] = upload.name
    cached.write_text(json.dumps(result, indent=2, ensure_ascii=False))
    return result, False


def load_readings():
    """Every saved reading (command line and web app), one per file."""
    seen, rows = set(), []
    for f in sorted((ROOT / "outputs").glob("*.json")) + sorted(CACHE.glob("*.json")):
        try:
            r = json.loads(f.read_text())
        except Exception:
            continue
        usage = r.get("usage") or []
        key = json.dumps(usage, sort_keys=True)
        if not usage or key in seen:
            continue
        seen.add(key)
        timed = [u["seconds"] for u in usage if u.get("seconds") is not None]
        rows.append({"photo": any(u.get("step") == "transcribe" for u in usage),
                     "in": sum(u.get("input_tokens", 0) for u in usage),
                     "out": sum(u.get("output_tokens", 0) for u in usage),
                     "seconds": sum(timed) if len(timed) == len(usage) else None,
                     "model": usage[-1].get("model", "")})
    return rows


def accuracy_tab():
    st.markdown("#### How accurate is it?")
    a, b, c = st.columns(3)
    a.metric("Fields read correctly", "110 / 110", help="On 11 real lab reports, after the last rule fix")
    b.metric("Kept-aside test", "49 / 50", help="5 reports never used while building, scored before any fix")
    c.metric("Unsafe errors", "0", help="Never stated anything more strongly than the report did")
    st.markdown("""
**What was tested.** 11 real laboratory reports, from **GIA, AGL, Lotus Gemology, IGI** and an Indian
**IIGJ (GTL Jaipur)** certificate for a Pukhraj, as PDFs and as images. For each one I wrote down by hand what
the report says (lab, report number, date, gemstone, species, natural or not, weight, how the weight was
measured, heat treatment and origin), then scored the tool against that answer key: 110 fields in all.

**Kept aside.** 5 of the 11 reports were never looked at while building. The tool got 49 of their 50 fields right
on the first try. The one miss was an AGL report that writes *"Standard: None"* to mean no heating. That wording
rule is now fixed, along with common Indian certificate wording such as *"Heated: No"*, *"Treatment: None"* and
*"Untreated"*, and weights printed in both carats and ratti.

**The safety rule.** The tool may say *not stated* when it isn't sure, but it must never say more than the report
does. Across all 110 fields it never did: no report was read as unheated, natural or from a named origin unless it
said so.

**Edge cases.** Three made-up test reports (the samples on the first tab) check the hard cases:
a seller claiming Kashmir when the report gives no origin, two reports for one ruby that disagree on weight and
heating, and a blurry phone photo. The blurry photo is how I found that the AI can misread digits without any
warning, which is why the tool now scores every photo for sharpness before trusting it.
""")
    with st.expander("What it can't do"):
        st.markdown("""
- **It can't prove a report is genuine.** It reads what the document says. Only the issuing lab's own record can
  confirm the report is real and belongs to this stone, so every result ends with the lab's check page and the
  number to enter.
- **It can't judge the stone itself.** Colour, quality and whether the stone in hand matches the report need a
  gemmologist.
- **Labs it hasn't seen yet** may word things differently. When it can't find a clear statement, it says
  *not stated* rather than guessing.
- **Very poor photos** are flagged as *Need a clearer scan* and their numbers are marked as needing confirmation.
""")
    st.markdown("<p class='hint'>The real reports used for testing are not published with the code, to respect the "
                "labs' and owners' rights. The test method and scores are in <code>eval/</code> on GitHub.</p>",
                unsafe_allow_html=True)


def models_tab():
    import pandas as pd
    st.markdown("#### Which AI, how fast, and what it costs")
    st.markdown("<p class='hint'>This prototype runs on Google Gemini because its free tier suits an assignment. "
                "In production AstroLaabh would use a paid model. Switching provider means changing one file "
                "(<code>gemx/llm.py</code>); the checks and rules stay the same.</p>", unsafe_allow_html=True)

    rows = load_readings()
    if not rows:
        st.info("No readings yet. Check a report first, then come back to this tab.")
        return
    photos = [r for r in rows if r["photo"]] or rows
    pdfs = [r for r in rows if not r["photo"]] or rows
    avg = lambda xs, k: sum(x[k] for x in xs) / len(xs)

    c1, c2 = st.columns(2)
    monthly = c1.select_slider("Reports a month", [100, 500, 1000, 2000, 5000, 10000], value=1000)
    photo_share = c2.slider("Share sent as photos (not PDFs)", 0, 100, 80, step=10, format="%d%%") / 100
    batch = st.toggle("Use the batch discount (results within hours instead of seconds)")

    tin = photo_share * avg(photos, "in") + (1 - photo_share) * avg(pdfs, "in")
    tout = photo_share * avg(photos, "out") + (1 - photo_share) * avg(pdfs, "out")

    # measured speed, per model actually used
    speed = {}
    for r in rows:
        if r["seconds"] is not None:
            speed.setdefault(r["model"], []).append(r["seconds"])

    m1, m2, m3 = st.columns(3)
    m1.metric("Reports measured", len(rows))
    m2.metric("Tokens per report (in / out)", f"{tin:,.0f} / {tout:,.0f}")
    timed = [s for v in speed.values() for s in v]
    m3.metric("Time per report (Gemini, free tier)", f"{sum(timed) / len(timed):.0f} s" if timed else "not yet",
              help="Measured on Gemini's free plan, where requests wait in a queue")
    if timed:
        st.caption(f"Speed is measured on {len(timed)} report{'s' if len(timed) != 1 else ''} read on Gemini's free plan, "
                   "where requests wait in a shared queue, so this is far slower than a paid plan would be. "
                   "A typed PDF needs one quick call; a photo needs a second call to copy its text, which is the slow part.")

    table = []
    for company, model, pin, pout, boff, used in PROVIDERS:
        per = per_check(tin, tout, pin, pout) * ((1 - boff) if batch else 1)
        secs = speed.get(model)
        if secs:
            sp = f"{sum(secs) / len(secs):.0f} s (free tier, {len(secs)} measured)"
        elif used:
            sp = "measured on the next fresh check"
        else:
            sp = "not tested (needs a paid key)"
        table.append({"Company": company, "Model": model + (" ✓ used" if used else ""),
                      "Price per 1M tokens (in / out)": f"${pin:.2f} / ${pout:.2f}",
                      "Time per report": sp,
                      "Per check": f"${per:.4f}",
                      f"{monthly:,} reports a month": f"${per * monthly:,.2f}  (₹{per * monthly * USD_INR:,.0f})",
                      "_usd": per * monthly})
    df = pd.DataFrame(table)
    st.dataframe(df.drop(columns="_usd"), hide_index=True, width="stretch")

    st.markdown(f"**Monthly AI bill for {monthly:,} reports (USD)**")
    st.bar_chart(df.set_index("Model")["_usd"].sort_values(), horizontal=True, color="#b08d57")

    with st.expander("How these numbers are worked out"):
        st.markdown(f"""
- **Tokens** are measured from this tool's own readings: a photo needs two AI calls (copy the text, then pick out the
  fields), a PDF needs one. Costs include realistic extras: 30% of checks read a second document, and 20% for retries.
- **Prices** are each company's Standard rate for short prompts, checked on 24 Dec 2026 on their own pricing pages.
  Gemini is shown at its price from 1 Jan 2027 (it doubles then). Batch discount: 50% for Google, Anthropic and
  OpenAI; 20% for xAI.
- **Speed** is measured only for Gemini, because it is the only model this prototype could run for free. The app
  records the time of every AI call, so adding a paid key for another model fills in its speed automatically.
- **Other models are estimates.** Each company counts tokens differently, especially for photos, and models that
  think before answering produce extra output. Expect up to about 50% difference until the test set is re-run.
- **Cheaper is only better if it stays safe.** Before switching, re-run the 11 test reports (`python evaluate.py --run`)
  and keep a model only if it still makes zero unsafe errors.
- ₹ at {USD_INR} to the dollar.
""")


tab_check, tab_accuracy, tab_models = st.tabs(["Check a report", "How accurate is it?", "AI models & cost"])

with tab_models:
    models_tab()

with tab_accuracy:
    accuracy_tab()

with tab_check:
    use_sample = st.toggle("Try it with a sample (no files needed)")
    if use_sample:
        pick = st.selectbox("Sample", list(SAMPLES))
        kind, first_rel, other = SAMPLES[pick]
        report = SampleFile(first_rel)
        if kind == "claim":
            mode = "Seller's description against the report"
            claim_text = (ROOT / other).read_text() if other.endswith(".txt") else other
            second = None
            st.markdown(f"<p class='hint'>Report: <b>{report.name}</b><br>Seller's description: “{claim_text.strip()}”</p>",
                        unsafe_allow_html=True)
        else:
            mode = "Two reports for the same stone"
            claim_text, second = "", SampleFile(other)
            st.markdown(f"<p class='hint'>Reports: <b>{report.name}</b> and <b>{second.name}</b></p>",
                        unsafe_allow_html=True)
        st.markdown("<p class='hint'>Samples are synthetic reports from a fictional lab, made for testing.</p>",
                    unsafe_allow_html=True)
    else:
        mode = st.radio("What do you want to check?",
                        ["Seller's description against the report",
                         "Two reports for the same stone",
                         "Seller's report against the lab's own record"],
                        label_visibility="visible")

        report = st.file_uploader("The seller's lab report (PDF or photo)", type=TYPES)

        claim_text, second = "", None
        if mode.startswith("Seller's description"):
            claim_text = st.text_area("The seller's description",
                                      placeholder="e.g. Natural unheated Kashmir Neelam, 5.21 ct, GRS certified",
                                      height=110)
            st.markdown("<p class='hint'>Paste the listing text as the seller wrote it. The check picks out the gemstone, "
                        "weight, heat treatment, origin, lab and report number.</p>", unsafe_allow_html=True)
        elif mode.startswith("Two reports"):
            second = st.file_uploader("The second report", type=TYPES, key="second")
        else:
            second = st.file_uploader("The lab's own record (save the lab's verification page as PDF or screenshot)",
                                      type=TYPES, key="lab")
        st.markdown("<p class='hint'>Uploaded files are read by Google Gemini. Please don't upload documents "
                    "you need to keep private.</p>", unsafe_allow_html=True)
        if DAILY_LIMIT is not None:
            left = max(DAILY_LIMIT - used_today(), 0)
            st.markdown(f"<p class='hint'>{left} of {DAILY_LIMIT} free checks left today. Samples don't use any.</p>",
                        unsafe_allow_html=True)

    ready = report is not None and (claim_text.strip() if mode.startswith("Seller's description") else second is not None)
    if st.button("Check report", type="primary", disabled=not ready, width="stretch"):
        try:
            with st.status("Checking…", expanded=True) as status:
                first, cached1 = read_upload(report, status)
                other, cached2 = (read_upload(second, status) if second is not None else (None, True))
                status.write("Comparing with fixed rules…")
                claim = parse_claim(claim_text) if claim_text.strip() else None
                claim_rows = compare_claim(first, claim) if claim else None
                report_rows = compare_reports(first, other) if other else None
                lab_record = mode.startswith("Seller's report against")
                doc = render(first, claim, claim_rows, other, report_rows, second_is_lab_record=lab_record)
                status.update(label="Done", state="complete", expanded=False)
            card = report_card(first, claim_text, claim_rows, other, report_rows, second_is_lab_record=lab_record)
            st.session_state["last"] = {"doc": doc, "card": card, "name": Path(report.name).stem,
                                        "results": [first] + ([other] if other else []),
                                        "fresh": [not cached1] + ([not cached2] if other else [])}
        except LimitReached as e:
            st.info(str(e))
        except SystemExit as e:          # friendly messages from the AI layer (quota, no key)
            st.error(str(e))
        except Exception as e:
            st.error(f"Something went wrong: {e}")

    last = st.session_state.get("last")
    if last:
        for r in last["results"]:
            if r.get("unclear_scan"):
                why = " and ".join(sorted({w for q in r.get("scan_quality", []) if q["unclear"] for w in q["reasons"]}))
                st.warning(f"**Need a clearer scan.** {r['file']} is {why or 'unclear'}, so letters and numbers "
                           "may be misread. The report number, date and weight are marked *needs confirmation*. "
                           "Ask the seller for a sharp, well-lit photo taken straight on, or the original PDF.")
        d1, d2 = st.columns(2)
        d1.download_button("Download report card (PDF)", last["card"], file_name=f"AstroLaabh_card_{last['name']}.pdf",
                           mime="application/pdf", type="primary", width="stretch")
        d2.download_button("Download full check (HTML)", last["doc"].encode("utf-8"),
                           file_name=f"AstroLaabh_check_{last['name']}.html", mime="text/html", width="stretch")
        with st.expander("How to read this result"):
            st.markdown("""
- 🟢 **Matches**: the report says the same as the seller (or the two reports agree).
- 🔴 **Does not match**: the report says something different. Don't go ahead until the seller explains it.
- 🟡 **Not confirmed by the report**: the report doesn't mention it, so the seller's claim is unsupported.
  For example, a report that says *natural* doesn't say *unheated*.
- **Not stated** in *What the report says* means the report has no clear statement for that field. The tool never
  fills a gap with a guess.
- Every fact shows the **page and exact words** it was read from, so you can check it against the report yourself.
- **Confirm it with the lab** gives the lab's own check page. That's the only way to know the report is genuine.
""")
        # data: URL = isolated frame with its own origin, so text read from uploads can't reach the app
        st.iframe("data:text/html;base64," + base64.b64encode(last["doc"].encode("utf-8")).decode(), height=1500)

        with st.expander("Cost of this check"):
            for r, fresh in zip(last["results"], last["fresh"]):
                c = cost_of(r.get("usage", []))
                note = "" if fresh else " (reused an earlier reading, so this check cost nothing new)"
                st.write(f"**{r['file']}**: {c['calls']} AI calls, {c['input_tokens']:,} input and "
                         f"{c['output_tokens']:,} output tokens, about ${c['usd']:.4f}{note}")
        with st.expander("Scan quality"):
            st.caption("Photos are scored before reading. Below 40 sharpness or 80 contrast, the scan is treated as "
                       "unclear. Real reports in testing scored 59–154 sharpness and 134–255 contrast.")
            for r in last["results"]:
                qs = r.get("scan_quality") or []
                if not qs:
                    st.write(f"**{r['file']}**: PDF with a text layer, so the text is exact (no scan to score).")
                for q in qs:
                    verdict = "unclear: " + ", ".join(q["reasons"]) if q["unclear"] else "clear"
                    st.write(f"**{r['file']}**, page {q['page']}: sharpness {q['sharpness']}, "
                             f"contrast {q['contrast']} → {verdict}")
        with st.expander("Technical details (what the AI read, and every check)"):
            st.json(last["results"][0], expanded=False)

st.markdown("""<div style="text-align:center;color:#8a8378;font-size:.8rem;margin-top:3rem;padding-top:1rem;border-top:1px solid #ebe5da">
Built by Tanay Soni for the AstroLaabh Founder's Office assignment ·
<a href="https://github.com/sonitanay23/astrolaabh-report-check" style="color:#8a6a3a">Code on GitHub</a><br>
A prototype: it reads what a report says and does not prove that a report is genuine.</div>""", unsafe_allow_html=True)
