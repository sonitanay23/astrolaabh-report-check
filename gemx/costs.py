"""Gemini prices (USD per 1 million tokens, paid Standard tier) and cost of a reading.

Source: Google AI Studio pricing page, checked 24 Dec 2026.
gemini-3.6-flash and gemini-3.8-flash: $0.75 input / $3.75 output through 2026,
doubling to $1.50 / $7.50 from 1 January 2027. Batch API: half price.
gemini-3.7-flash: not shown on the page when checked; assumed equal to 3.6/3.8 (flagged).
"""
PRICES_2026 = {
    "gemini-3.8-flash": (0.75, 3.75),
    "gemini-3.7-flash": (0.75, 3.75),       # assumption, see above
    "gemini-3.6-flash": (0.75, 3.75),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "gemini-2.5-flash-lite": (0.10, 0.40),
}
PRICES_2027 = {**PRICES_2026,
               "gemini-3.8-flash": (1.50, 7.50), "gemini-3.7-flash": (1.50, 7.50), "gemini-3.6-flash": (1.50, 7.50)}
DEFAULT = (1.50, 7.50)   # unknown model: use the higher 2027 Flash price, to stay on the safe side


def cost_of(usage, prices=PRICES_2027):
    """Cost of a list of usage entries (one per AI call), at the given price table."""
    inp = sum(u.get("input_tokens", 0) for u in usage)
    out = sum(u.get("output_tokens", 0) for u in usage)
    usd = sum(u.get("input_tokens", 0) / 1e6 * prices.get(u.get("model"), DEFAULT)[0]
              + u.get("output_tokens", 0) / 1e6 * prices.get(u.get("model"), DEFAULT)[1] for u in usage)
    return {"calls": len(usage), "input_tokens": inp, "output_tokens": out, "usd": usd}


# All providers compared in the app and the cost report.
# (company, model, input $/1M, output $/1M, batch discount, used in this project?)
# Standard tier, short prompts. Checked 24 Dec 2026 on each company's own pricing page:
#   Google ai.google.dev/pricing (2027 price) · Anthropic platform.claude.com/docs/en/about-claude/pricing
#   OpenAI developers.openai.com/api/docs/pricing · xAI docs.grok.com/developers/pricing
PROVIDERS = [
    ("Google", "gemini-3.6-flash", 1.50, 7.50, 0.50, True),
    ("Anthropic", "Claude Haiku 5.5", 0.10, 0.50, 0.50, False),
    ("Anthropic", "Claude Sonnet 5.6", 2.00, 10.00, 0.50, False),
    ("Anthropic", "Claude Opus 5.6", 4.00, 20.00, 0.50, False),
    ("OpenAI", "gpt-6-luna", 0.10, 0.50, 0.50, False),
    ("OpenAI", "gpt-6.1-terra", 1.00, 5.00, 0.50, False),
    ("OpenAI", "gpt-6.2-sol", 2.00, 10.00, 0.50, False),
    ("OpenAI", "gpt-6.3-astra", 8.00, 40.00, 0.50, False),
    ("xAI", "grok-4.3", 1.25, 2.50, 0.20, False),
    ("xAI", "grok-4.7", 2.00, 6.00, 0.20, False),
]
EXTRA_DOCS = 0.30       # assumption: 30% of checks also read a second report or a lab record
RETRY_OVERHEAD = 0.20   # assumption: re-reads, failed calls, unclear scans re-uploaded
REALISTIC = (1 + EXTRA_DOCS) * (1 + RETRY_OVERHEAD)
USD_INR = 96            # rounded, Dec 2026


def per_check(tokens_in, tokens_out, price_in, price_out, realistic=True):
    """Estimated cost in USD of one check, from average tokens per report."""
    return (tokens_in * price_in + tokens_out * price_out) / 1e6 * (REALISTIC if realistic else 1)
