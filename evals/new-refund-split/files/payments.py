from decimal import Decimal


def charge_total(order):
    """order['amount'] is a Decimal in USD."""
    return order["amount"]
