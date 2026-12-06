---
name: penny-drift
description: Prove money code is exact to the cent. Finds money handled with floats, hidden rounding, two-decimal assumptions and splits that don't add up, then runs thousands of random orders through the code against an exact reference and fixes it until zero are wrong. Use whenever code calculates prices, totals, tax, discounts, fees, refunds, invoices, payouts, installments, currency conversion or balances, when the user mentions a total that is "off by a cent", rounding errors, float vs Decimal, or multi-currency, and after writing or changing any money calculation, even if the user didn't ask for a check.
---

# Penny Drift

Money bugs hide well. Floats look right in hand-written tests (`19.99 * 2` prints `39.98`), and then 1 order in 5 comes out a cent off, refunds don't match charges, installments don't add up to the total, and yen get decimals. Each error is tiny; together they become reconciliation work, support tickets and audit findings.

This skill doesn't argue about it. It measures: thousands of random orders through the real code, compared with an exact calculation of the business rules. Then it fixes the code until that number is zero.

## The workflow

### 1. Find the money code

Run the scanner for a first pass:

```bash
python <skill-dir>/scripts/scan.py <project-dir>
```

It flags floats carrying money (Python, JS/TS), float database columns (SQL, Prisma, Django/SQLAlchemy), `Decimal(0.1)`, implicit rounding (`round(x, 2)`, `toFixed(2)`, `Math.round(x * 100) / 100`) and splits by division. These are leads. Also read the code paths around them: where amounts are parsed (JSON, forms, CSV), stored, computed, displayed and sent to a payment provider.

### 2. Write down the rules before judging the code

Correct money code means "follows the business rules exactly", so the rules come first. For each calculation, establish:

- **Currencies** and their decimal places (USD 2, JPY 0, KWD 3: see `references/money-rules.md`).
- **Rounding mode** (half-up, half-even/banker's, down) and **where** rounding happens: per line or once per order. Both exist in real tax law; it's a business decision, not a coding one.
- **Order of operations:** discount before tax? Fees on the gross or the net?
- **Splits:** installments, refunds, revenue shares. Must the parts add up to the whole exactly, and who gets the leftover cent?

Take these from the user's spec, tickets, tax rules or existing behaviour the business relies on. If a rule is unknown, **ask** instead of picking one. Write the rules into a short SPEC (a docstring or markdown file is enough).

### 3. Build an exact reference and run the fuzzer

Write a harness file (see the docstring in `scripts/fuzz.py` and `examples/checkout/harness.py`):

- `generate(rng)`: random but realistic cases: real catalog-style prices, every supported currency, quantities, coupons, and the awkward ones (half-cent results like 9.995, 0-decimal currencies, totals not divisible by the split count, refunds).
- `expected(case)`: the rules from step 2, computed with `Fraction` or `Decimal`. **Write it from the rules, not by copying the code under test**, or the check proves nothing.
- `actual(case)`: calls the real code. For a non-Python codebase, call it through a subprocess, a small CLI, or the HTTP endpoint.

```bash
python <skill-dir>/scripts/fuzz.py --harness harness.py --path <dir-with-the-code> --cases 10000 --seed 1
```

It reports how many cases are wrong, which fields, the largest error, the net drift summed over all cases, and concrete failing examples. Run it **before** changing anything: that number is the baseline.

If a failure turns out to be a mistake in your reference rather than the code, fix the reference and tell the user what you got wrong. Don't quietly change the rules to make the code pass.

### 4. Fix the code

The usual fixes, in order:

1. **Exact types end to end:** integer minor units (cents) or a decimal type. Parse incoming amounts from strings, never via float. Store in `NUMERIC`/`DECIMAL` or integer columns. Send amounts as strings or integer minor units in JSON.
2. **One explicit rounding function** with the agreed mode, applied exactly where the rules say: not scattered `round()` calls.
3. **Per-currency decimals** from a table (ISO 4217), not a hard-coded 2.
4. **Allocation that adds up:** divide in minor units with `divmod`, give leftover units to the first parts (or as the rules say).
5. **Display formatting separate from calculation:** format at the edge, calculate in exact types.

Match the project's language and libraries (Python `decimal`, Java `BigDecimal`, JS integer cents or a library like dinero.js / big.js, Go `int64` cents or `shopspring/decimal`, Ruby `BigDecimal`/money gem). Don't add a dependency if the language already has a good exact type.

If floats are already in a **database or ledger in production**, changing the code isn't enough. Say so plainly and propose the migration (column type change, backfill, reconciliation of existing records) as a separate, reviewed step. Don't run it.

### 5. Re-run and report

Re-run the fuzzer with the same seed and case count until 0 are wrong, then once more with a different seed. Report:

```
## Penny drift: <module>

Wrong results in 10,000 random orders: 8,188 -> 0   (seed 1; also 0 with seed 2)

| Bug | Example | Fix |
|---|---|---|
| float rounding: 9.995 -> 9.99 | USD 1x99.95, 10% off: discount 9.99, expected 10.00 | Decimal, half-up |
| installments don't add up | total 97.93 split as 3 x 32.65 = 97.95 | divmod in cents |
...

Rules I assumed (please confirm): <e.g. tax rounded once per order>
Needs you: <e.g. migrate orders.total from DOUBLE to NUMERIC(12,2)>
```

Keep it short; the count and the examples are the proof. Add the harness to the project's test suite (a test that runs a few thousand seeded cases) so the number stays at zero.

## Scope

- **Quick check** (one function): rules in two lines, a harness with 1,000 cases, fix, report the before/after count.
- **Full review** (a checkout, billing or payout system): every money path from input to storage to provider.
- If there's no money code, say so in one line and stop.
