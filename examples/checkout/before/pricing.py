"""Checkout pricing, as an AI assistant might first write it. Looks right, passes a few hand-written tests."""

TAX_RATES = {"USD": 0.08875, "EUR": 0.19, "JPY": 0.10}


def checkout(items, currency, coupon_pct=0):
    """items: list of (unit_price, qty) with unit_price as a string like "19.99"."""
    subtotal = 0.0
    discount = 0.0
    tax = 0.0
    for price, qty in items:
        line = float(price) * qty
        line_discount = round(line * coupon_pct / 100, 2)
        line_tax = round((line - line_discount) * TAX_RATES[currency], 2)
        subtotal += line
        discount += line_discount
        tax += line_tax
    total = round(subtotal - discount + tax, 2)
    return {
        "subtotal": round(subtotal, 2),
        "discount": round(discount, 2),
        "tax": round(tax, 2),
        "total": total,
    }


def installments(total, currency, n=3):
    each = round(total / n, 2)
    return [each] * n
