import os
import anthropic
from dotenv import load_dotenv
from database import record_usage, usage_summary

load_dotenv()

MODEL = os.getenv("MODEL", "claude-sonnet-5-5")
PRICE_IN = float(os.getenv("PRICE_INPUT_PER_MTOK", "3"))
PRICE_OUT = float(os.getenv("PRICE_OUTPUT_PER_MTOK", "15"))
BUDGET = float(os.getenv("PROJECT_BUDGET_USD", "5"))
RESERVE = 0.01  # stop AI calls when less than this is left
_client = None


class BudgetExceeded(RuntimeError):
    """The project budget is finished, so no more AI calls are made."""


def remaining_budget():
    return BUDGET - usage_summary()["cost_usd"]


def _get_client():
    global _client
    if _client is None:
        key = os.getenv("ANTHROPIC_API_KEY")
        if not key or key == "your-key-here":
            raise RuntimeError("ANTHROPIC_API_KEY is missing. Add it to your .env file.")
        _client = anthropic.Anthropic(api_key=key)  # the key stays on the server only
    return _client


def call_claude(endpoint, prompt, max_tokens=1000, user_id=None):
    """Single place for every AI call, so every request is logged for the usage dashboard."""
    if remaining_budget() < RESERVE:
        raise BudgetExceeded("The AI budget is finished.")
    try:
        r = _get_client().messages.create(
            model=MODEL, max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception:
        record_usage(endpoint, 0, 0, 0, False, user_id)
        raise
    i, o = r.usage.input_tokens, r.usage.output_tokens
    record_usage(endpoint, i, o, (i * PRICE_IN + o * PRICE_OUT) / 1_000_000, True, user_id)
    return "".join(b.text for b in r.content if b.type == "text")
