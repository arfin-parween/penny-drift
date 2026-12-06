# Money rules reference

Facts and decisions that come up when making money code exact. Where something is a business or legal decision, this file says so: ask the user rather than choosing.

## Contents
1. Currency decimal places
2. Rounding modes
3. Where to round: per line or per order
4. Allocation and splits
5. Types by language
6. Storage and transport
7. Common bugs and their tells

---

## 1. Currency decimal places (ISO 4217 minor units)

Most currencies use 2. The exceptions cause most multi-currency bugs:

| Decimals | Examples |
|---|---|
| 0 | JPY (yen), KRW (won), VND, CLP, ISK, UGX, XAF, XOF |
| 3 | KWD, BHD, OMR, JOD, TND, LYD, IQD |
| 2 | USD, EUR, GBP, INR, CNY, AUD, CAD, and most others |

Payment providers sometimes differ from ISO for specific currencies (for example, accepting only whole units for a 2-decimal currency). Check the provider's currency documentation for the currencies the project supports.

## 2. Rounding modes

| Mode | 2.345 -> | -2.345 -> | Where it's used |
|---|---|---|---|
| Half-up (away from zero) | 2.35 | -2.35 | Most retail pricing and many tax rules |
| Half-even (banker's) | 2.34 | -2.34 | Python `round()` on Decimal, many accounting systems, IEEE default |
| Down (truncate) | 2.34 | -2.34 | Some fee and interest rules |
| Up (away from zero) | 2.35 | -2.35 | Some fee rules |

Floats add a third, accidental mode: the decimal you see isn't the value stored. `round(2.675, 2)` gives `2.67` in Python, and `(1.005).toFixed(2)` gives `"1.00"` in JavaScript, because 2.675 and 1.005 are stored as slightly less than they look.

Which mode applies is a **business/legal decision**. Find it in the spec, tax rules or finance team's requirements.

## 3. Where to round: per line or per order

Rounding each line and adding the rounded lines gives a different total from adding exact lines and rounding once. Both are legitimate and both appear in tax law and invoicing standards. The difference per order is usually a cent or two, but it must be **consistent** with what the business has chosen and with what the payment provider and accounting system expect. Ask which one applies.

Order of operations is a rule too: discount before or after tax, fees on gross or net, coupons before or after shipping.

## 4. Allocation and splits

Dividing an amount into parts (installments, refunds across items, revenue shares, splitting a bill) must produce parts that add up to the whole exactly.

```
units = total in minor units (e.g. 9793 cents)
base, extra = divmod(units, n)          # 3264, 1
parts = [base + 1 if i < extra else base for i in range(n)]   # 3265, 3264, 3264
```

For weighted shares (70/30), compute each share by floor, then hand out the leftover units by largest remainder. Who receives the leftover cent is a business rule.

## 5. Types by language

| Language | Use | Avoid for money |
|---|---|---|
| Python | `decimal.Decimal` (from strings) or `int` cents | `float`, `Decimal(0.1)` |
| JavaScript / TypeScript | integer cents (`number` up to 2^53, or `bigint`), or a decimal library (big.js, decimal.js, dinero.js) | `parseFloat`, `toFixed` for calculation |
| Java / Kotlin | `BigDecimal` with explicit `RoundingMode`, or `long` cents | `double`, `new BigDecimal(0.1)` |
| C# | `decimal` | `double`, `float` |
| Go | `int64` cents or `shopspring/decimal` | `float64` |
| Ruby | `BigDecimal`, the `money` gem, or integer cents | `Float` |
| SQL | `NUMERIC(p, s)` / `DECIMAL(p, s)`, or `BIGINT` cents | `FLOAT`, `DOUBLE`, `REAL` |

## 6. Storage and transport

- **Database:** `NUMERIC`/`DECIMAL` with enough scale for the currencies supported (3 decimals for KWD), or integer minor units plus a currency column.
- **JSON / APIs:** send strings (`"19.99"`) or integer minor units (`1999`) with the currency. A JSON number is parsed as a float by most clients.
- **Payment providers:** most take integer minor units. Check whether a currency is zero-decimal for that provider before multiplying by 100.
- **Existing float data:** a code fix doesn't repair stored values. Plan a migration and a reconciliation report; treat it as a separate, reviewed change.

## 7. Common bugs and their tells

| Tell in code | Bug |
|---|---|
| `float(price)`, `parseFloat(amount)` | Binary rounding error enters at parse time |
| `round(x, 2)` scattered through a calculation | Rounding at inconsistent points, wrong mode |
| A hard-coded `2` or `* 100` with a currency variable nearby | 0- and 3-decimal currencies broken |
| `total / n` for installments | Parts don't add up to the total |
| Refund computed with a different formula from the charge | Refund differs from charge by a cent |
| Summing already-rounded displayed values | Report totals differ from ledger totals |
| Currency conversion rounded before summing | FX drift grows with order size |
| Negative amounts rounded with a positive-only helper (`floor(x + 0.5)`) | Refunds round the wrong way |
