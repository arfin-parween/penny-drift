"""Harness for examples/checkout. expected() follows SPEC.md with exact fractions; it shares no code with pricing.py."""
from fractions import Fraction
from math import floor

import pricing  # whichever version --path points at

EXPONENT = {"USD": 2, "EUR": 2, "JPY": 0}
TAX = {"USD": Fraction("0.08875"), "EUR": Fraction("0.19"), "JPY": Fraction("0.10")}
PRICES = {
    "USD": ["0.99", "1.10", "2.675", "4.35", "9.99", "19.99", "24.95", "49.00", "99.95", "149.99"],
    "EUR": ["0.49", "1.15", "3.30", "7.85", "12.99", "29.90", "59.00", "89.95"],
    "JPY": ["98", "150", "480", "980", "1280", "1980", "3300", "12800"],
}
COUPONS = [0, 0, 5, 10, 15, 33]


def half_up(x: Fraction, currency: str) -> Fraction:
    """Round half-up to the currency's smallest unit. Amounts here are never negative."""
    scale = 10 ** EXPONENT[currency]
    return Fraction(floor(x * scale + Fraction(1, 2)), scale)


def generate(rng):
    currency = rng.choice(list(PRICES))
    items = [(rng.choice(PRICES[currency]), rng.randint(1, 6)) for _ in range(rng.randint(1, 5))]
    return {"items": items, "currency": currency, "coupon": rng.choice(COUPONS)}


def expected(case):
    cur = case["currency"]
    subtotal = half_up(sum(Fraction(p) * q for p, q in case["items"]), cur)
    discount = half_up(subtotal * case["coupon"] / 100, cur)
    tax = half_up((subtotal - discount) * TAX[cur], cur)
    total = subtotal - discount + tax
    unit = Fraction(1, 10 ** EXPONENT[cur])
    units = int(total / unit)
    base, extra = divmod(units, 3)
    parts = [(base + (1 if i < extra else 0)) * unit for i in range(3)]
    return {"subtotal": subtotal, "discount": discount, "tax": tax, "total": total,
            "installments": parts, "installments_sum": sum(parts)}


def actual(case):
    r = pricing.checkout(case["items"], case["currency"], case["coupon"])
    parts = pricing.installments(r["total"], case["currency"])
    return {**r, "installments": parts, "installments_sum": sum(Fraction(str(p)) for p in parts)}


def describe(case):
    lines = " + ".join(f"{q}x{p}" for p, q in case["items"])
    coupon = f", {case['coupon']}% off" if case["coupon"] else ""
    return f"{case['currency']} {lines}{coupon}"
