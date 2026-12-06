# Checkout pricing rules

The business rules both versions of `pricing.py` are meant to follow. The harness checks them against these rules, not against each other.

1. **Currencies:** USD and EUR have 2 decimal places; JPY has none (whole yen).
2. **Subtotal:** the sum of unit price × quantity for every line. Unit prices are exact catalog values such as `"19.99"`.
3. **Discount:** coupon percentage × subtotal, rounded **half-up** to the currency's smallest unit, once for the whole order.
4. **Tax:** tax rate × (subtotal − discount), rounded **half-up** once for the whole order. Rates: USD 8.875%, EUR 19%, JPY 10%.
5. **Total:** subtotal − discount + tax.
6. **Installments:** the total split into 3 payments in the smallest currency unit. They must add up to the total exactly; any leftover cents go to the first payments.
