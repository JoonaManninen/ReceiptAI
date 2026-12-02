import json
import urllib.request
from functools import lru_cache

# Target currencies you can unify everything into
TARGET_CURRENCIES = {
    "EUR": "EUR (€)",
    "USD": "USD ($)",
    "GBP": "GBP (£)",
    "ORIGINAL": "Original (No Conversion)",
}

# Fallback rates relative to 1 EUR for common incoming receipt currencies
FALLBACK_RATES_FROM_EUR: dict[str, float] = {
    "EUR": 1.0,
    "USD": 1.09,
    "GBP": 0.84,
    "CHF": 0.94,
    "SEK": 11.40,
    "NOK": 11.75,
    "DKK": 7.46,
    "CAD": 1.48,
    "AUD": 1.63,
    "JPY": 162.0,
}


@lru_cache(maxsize=1)
def get_eur_rates() -> tuple[dict[str, float], bool]:
    """
    Fetches live ECB exchange rates (base EUR) for ~30 major currencies.
    Returns (rates_dict, is_live). Falls back cleanly if offline.
    """
    try:
        req = urllib.request.Request(
            "https://api.frankfurter.app/latest?from=EUR",
            headers={"User-Agent": "ReceiptAI/1.0"},
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            rates = {"EUR": 1.0, **data.get("rates", {})}
            return rates, True
    except Exception:
        return FALLBACK_RATES_FROM_EUR.copy(), False


def convert_amount(amount: float | None, from_currency: str, to_currency: str) -> float | None:
    """Converts any major currency into EUR, USD, or GBP via EUR."""
    if amount is None:
        return None
    src = from_currency.upper().strip()
    dst = to_currency.upper().strip()
    if dst == "ORIGINAL" or src == dst:
        return round(amount, 2)

    rates, _ = get_eur_rates()
    src_rate = rates.get(src)
    dst_rate = rates.get(dst)
    if not src_rate or not dst_rate:
        return round(amount, 2)

    eur_value = amount / src_rate
    return round(eur_value * dst_rate, 2)