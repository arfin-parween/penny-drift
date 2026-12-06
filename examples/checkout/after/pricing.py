"""Checkout pricing after penny-drift: integer minor units, one rounding rule, per-currency decimals."""
from decimal import ROUND_HALF_UP, Decimal

MINOR_UNITS = {"USD": 2, "EUR": 2, "JPY": 0}  # ISO 4217 exponents
TAX_RATES = {"USD": Decimal("0.08875"), "EUR": Decimal("0.19"), "JPY": Decimal("0.10")}


def _to_minor(amount: Decimal, currency: str) -> int:
    """Round half-up to the currency's smallest unit and return it as an integer (cents, yen)."""
    scale = Decimal(10) ** MINOR_UNITS[currency]
    return int((amount * scale).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _from_minor(minor: int, currency: str) -> Decimal:
    return Decimal(minor).scaleb(-MINOR_UNITS[currency])


def checkout(items, currency, coupon_pct=0):
    """items: list of (unit_price, qty) with unit_price as a string like "19.99"."""
    subtotal = _to_minor(sum(Decimal(price) * qty for price, qty in items), currency)
    discount = _to_minor(_from_minor(subtotal, currency) * Decimal(coupon_pct) / 100, currency)
    tax = _to_minor(_from_minor(subtotal - discount, currency) * TAX_RATES[currency], currency)
    total = subtotal - discount + tax
    return {k: _from_minor(v, currency) for k, v in
            {"subtotal": subtotal, "discount": discount, "tax": tax, "total": total}.items()}


def installments(total, currency, n=3):
    """Split so the parts add up to the total exactly; leftover units go to the first payments."""
    minor = _to_minor(Decimal(total), currency)
    base, extra = divmod(minor, n)
    return [_from_minor(base + (1 if i < extra else 0), currency) for i in range(n)]
