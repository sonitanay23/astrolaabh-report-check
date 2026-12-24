"""Find a Gemini model that works on your free key and save it to .env.

It sends each candidate model one tiny message ("Reply OK") and keeps the first one that answers.
"""
import os
from pathlib import Path

from google import genai

from gemx.llm import candidate_models, load_env

load_env()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
cands = candidate_models(client)
print("Testing models (one tiny request each):")
chosen = None
for name in cands:
    try:
        r = client.models.generate_content(model=name, contents="Reply with the word OK.")
        print(f"  {name:28} works")
        chosen = name
        break
    except Exception as e:
        msg = str(e)
        reason = "no free quota (limit 0)" if "limit: 0" in msg else \
                 "rate/daily limit hit, try later" if "429" in msg else msg[:80]
        print(f"  {name:28} no  ({reason})")

if not chosen:
    raise SystemExit("\nNo model worked right now. If they say 'try later', wait a few minutes and rerun.")

env = Path(__file__).parent / ".env"
lines = [l for l in env.read_text().splitlines() if not l.startswith("GEMINI_MODEL=")]
lines.append(f"GEMINI_MODEL={chosen}")
env.write_text("\n".join(lines) + "\n")
print(f"\nSaved GEMINI_MODEL={chosen} to .env. The extractor will use it from now on.")
