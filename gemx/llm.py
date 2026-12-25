"""Talks to Gemini. Two jobs only:
  1. transcribe(): copy the text of an image page word for word
  2. extract():    pick out the report fields, each with an exact supporting quote

The model never decides anything final. Code in verify.py and rules.py checks its work.
"""
import json
import os
import re
import time
from pathlib import Path

from google import genai
from google.genai import types

TRANSCRIBE_PROMPT = """You are transcribing a gemstone laboratory report image.
Copy ALL visible text exactly as printed, line by line, top to bottom, left column before right column.
Rules:
- Do not correct, translate, summarise or add anything.
- Keep labels next to their values on the same line, e.g. "Carat Weight: 3.89 cts".
- If any text is too blurry, cut off or covered to read with confidence, write [illegible] in its place.
- If the image is not a gemstone laboratory report (e.g. a photo of a stone, an advert, a brochure
  cover), start your answer with the line NOT_A_REPORT and then transcribe whatever text is readable.
Return plain text only."""

EXTRACT_PROMPT = """You extract facts from a gemstone laboratory report. The report text is below,
split into pages marked [PAGE n].

Return JSON with exactly these keys:
  lab_name, report_number, report_date, material, variety, identity_statement,
  weight, treatment, origin, is_lab_report, notes

For every key except is_lab_report and notes, return either null or an object:
  {"value": "<short value>", "page": <page number>, "quote": "<exact text copied from that page>"}

Strict rules:
1. The quote MUST be copied character for character from the report text. Never paraphrase.
2. The value must be supported by the quote. If you cannot quote it, return null.
3. Never infer. Missing or [illegible] information is null.
   - "Natural sapphire" does NOT mean untreated. Only fill treatment from the report's
     treatment/enhancement statement.
   - Only fill origin from the report's own origin/provenance conclusion. Mentions of places in
     background text are not an origin conclusion.
   - General comments such as "rubies are commonly heated" are NOT a conclusion about this stone.
   - "Natural origin" (e.g. "Results confirm natural origin") means natural, not synthetic.
     It is NOT a geographic origin: put it in identity_statement, never in origin.
4. Field meanings:
   - lab_name: the laboratory that issued the report.
   - report_number: the report or document number.
   - report_date: the issue/examination/validation date printed on the report.
   - material: species or mineral, e.g. "Corundum", "Beryl".
   - variety: e.g. "Sapphire", "Ruby", "Emerald".
   - identity_statement: the exact phrase that says natural / synthetic / laboratory-grown,
     e.g. "Natural Corundum". null if the report does not say.
   - weight: the full weight text including any qualifier, e.g. "Stated by Client 20.73 cts".
   - treatment: the report's exact treatment/enhancement wording. If it is split across several
     labels (e.g. Standard / Additional), quote the most important one in quote and put the full
     combined wording in value.
   - origin: the geographic origin/provenance opinion.
   Indian certificates (GTL/IIGJ Jaipur, GII, IGI India and others) often differ:
   - report_number may be labelled "Certificate No.", "Ref. No." or "Report No.". Use that number,
     not a batch, invoice or serial number printed elsewhere.
   - variety may carry a Hindi or trade name, e.g. "Natural Yellow Sapphire (Pukhraj)": copy it as
     printed. Do not translate or add a name the report does not print.
   - weight may be given in carats and ratti together, e.g. "5.25 Cts (5.77 Ratti)": put the whole
     text in value so both figures are kept.
   - treatment may sit under "Comments", "Remarks" or "Conclusion" (e.g. "Heated", "Untreated",
     "Glass filled"). Quote it from there if there is no treatment label.
5. is_lab_report: true if the document is in the FORMAT of a gemstone laboratory report, i.e. it
   lists details of a specific stone (such as weight, identification, report number).
   Do NOT judge whether the report is genuine, real or a sample: that is checked separately.
   Watermarks such as "SAMPLE", "SPECIMEN" or "TEST DOCUMENT" do not make it false; mention them in notes.
   false only for things like a photo of a stone, an advert, or a brochure without stone details.
6. notes: a short list of anything uncertain, illegible or unusual. Empty list if none.

Report text:
"""


def load_env(project_dir=None):
    """Read GEMINI_API_KEY (and optional GEMINI_MODEL) from the .env file."""
    env_path = Path(project_dir or Path(__file__).resolve().parent.parent) / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    if not os.environ.get("GEMINI_API_KEY"):
        raise SystemExit("No GEMINI_API_KEY found. Put it in the .env file in your project folder.")


class Gemini:
    def __init__(self, model=None):
        load_env()
        self.client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        self.model = model or os.environ.get("GEMINI_MODEL") or self._pick_model()
        self.usage = []   # one entry per call, for the cost estimate
        self._no_thinking = set()

    def _pick_model(self):
        cands = candidate_models(self.client)
        if not cands:
            raise SystemExit("No Gemini Flash model found for this key.")
        print(f"(No GEMINI_MODEL in .env, trying {cands[0]}. Run list_models.py to test and save one.)")
        return cands[0]

    def _fallbacks(self):
        """The saved model first, then the other Flash models in case it is overloaded."""
        if not hasattr(self, "_fallback_list"):
            others = [m for m in candidate_models(self.client) if m != self.model]
            self._fallback_list = [self.model] + others
        return self._fallback_list

    def _call(self, contents, json_mode, step):
        last_error = None
        for model in self._fallbacks():
            # reading a report needs little reasoning, so keep "thinking" low: faster and cheaper
            config = types.GenerateContentConfig(
                temperature=0,
                response_mime_type="application/json" if json_mode else "text/plain",
                thinking_config=None if model in self._no_thinking else types.ThinkingConfig(thinking_level="low"))
            for attempt in range(2):
                try:
                    t0 = time.time()
                    resp = self.client.models.generate_content(model=model, contents=contents, config=config)
                    secs = time.time() - t0
                    print(f"   {step}: {model}, {secs:.1f}s")
                    return self._record(resp, step, model, secs)
                except Exception as e:
                    msg, last_error = str(e), e
                    if "thinking" in msg.lower() and "400" in msg and model not in self._no_thinking:
                        self._no_thinking.add(model)   # model doesn't accept the setting: retry without it
                        config.thinking_config = None
                        continue
                    if "limit: 0" in msg or ("per day" in msg and "429" in msg):
                        break    # this model has no free quota left: try the next model
                    busy = any(s in msg for s in ("503", "UNAVAILABLE", "500", "INTERNAL", "429", "RESOURCE_EXHAUSTED"))
                    if not busy:
                        raise    # a real error (bad input etc.): stop and show it
                    if attempt == 0:
                        print(f"   ({model} busy, retrying in 3s)")
                        time.sleep(3)
            print(f"   ({model} busy, switching model)")
        raise RuntimeError(f"All models busy or out of free quota. Try again in a few minutes. Last error: {last_error}")

    def _record(self, resp, step, model, seconds=None):
        meta = resp.usage_metadata
        self.usage.append({
            "step": step,
            "model": model,
            "input_tokens": getattr(meta, "prompt_token_count", 0) or 0,
            "output_tokens": (getattr(meta, "candidates_token_count", 0) or 0)
                             + (getattr(meta, "thoughts_token_count", 0) or 0),
            "seconds": round(seconds, 2) if seconds is not None else None,
        })
        return resp.text or ""

    def transcribe(self, image_bytes, mime):
        part = types.Part.from_bytes(data=image_bytes, mime_type=mime)
        return self._call([part, TRANSCRIBE_PROMPT], json_mode=False, step="transcribe")

    def extract(self, pages):
        text = "\n\n".join(f"[PAGE {p['page']}]\n{p['text']}" for p in pages)
        raw = self._call([EXTRACT_PROMPT + text], json_mode=True, step="extract")
        return parse_json(raw)


def candidate_models(client):
    """Plain Gemini Flash text models, newest version first, full Flash before Flash-Lite.
    Skips image, audio, live, preview and 'omni' models (often not on the free tier)."""
    names = [m.name.replace("models/", "") for m in client.models.list()]
    ok = [n for n in names if re.fullmatch(r"gemini-\d+(\.\d+)?-flash(-lite)?", n)]

    def key(n):
        version = float(re.search(r"gemini-(\d+(?:\.\d+)?)", n).group(1))
        return (-version, "lite" in n)
    return sorted(ok, key=key)


def parse_json(raw):
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    return json.loads(raw)
