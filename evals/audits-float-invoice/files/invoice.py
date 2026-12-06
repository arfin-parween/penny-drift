VAT = 0.20


def invoice(lines, currency="GBP"):
    """lines: list of dicts with 'price' (string like "12.49") and 'qty'. VAT is charged once on the net total."""
    net = sum(float(l["price"]) * l["qty"] for l in lines)
    vat = round(net * VAT, 2)
    return {"net": round(net, 2), "vat": vat, "gross": round(net + vat, 2), "currency": currency}
