# penny-drift

**Day 3 of [30 Days of Claude Skills](https://github.com/arfin-parween/30-days-of-claude-skills)**

![Before and after: 8,188 of 10,000 random orders off by at least a cent with float money code; 0 of 10,000 after the fix](assets/before-after.png)

Your AI wrote a checkout. It passes its tests. **8,188 of 10,000** random orders come out wrong by at least a cent.

`penny-drift` makes Claude prove money code is exact: it runs thousands of random orders through your code, compares every field with an exact calculation of your pricing rules, and fixes the code until zero are wrong.

```
BEFORE                                            AFTER
8,188 of 10,000 cases wrong (81.9%)   seed=1      0 of 10,000 cases wrong (0.0%)   seed=1

Wrong per field:
  installments           7,366
  installments_sum       7,366   max error 1.04
  total                  5,029   max error 1.03
  tax                    4,248   max error 0.55
  discount               2,509   max error 0.5
  subtotal                 209   max error 0.01

Examples:
  USD 1x99.95, 10% off
      discount: got 9.99, expected 10
  JPY 6x480, 33% off
      discount: got 950.4, expected 950
  USD 3x1.10 + 4x1.10 + 4x49.00 + 2x24.95 + 4x1.10
      installments: got [93.63, 93.63, 93.63], expected [93.64, 93.63, 93.63]
```

That's real output from [`examples/checkout`](examples/checkout), checked against the rules in its [SPEC.md](examples/checkout/SPEC.md). A second seed gives 8,205 wrong before and 0 after. Run it yourself:

```bash
git clone https://github.com/arfin-parween/penny-drift
cd penny-drift
python scripts/fuzz.py --harness examples/checkout/harness.py --path examples/checkout/before
python scripts/fuzz.py --harness examples/checkout/harness.py --path examples/checkout/after
```

## What was wrong

Nothing exotic. Just floats and `round()`, the way money code often gets written first:

- `round(9.995, 2)` gives `9.99`, because 9.995 is stored as 9.99499999… The rule says half-up: `10.00`.
- Tax rounded on every line instead of once per order, so it drifts from the rule.
- Yen given two decimals (`¥950.40`); yen have none.
- Three installments of `round(total / 3, 2)` that add up to more or less than the total.

## Why another money skill?

Several money skills already exist, and they're checklists: "use Decimal, not float". That's correct, but it doesn't tell you whether **your** code is wrong, how often, or whether the fix worked.

penny-drift measures it:

- **[`scripts/fuzz.py`](scripts/fuzz.py)** runs N random cases through your code and an exact reference built from your rules (`Fraction`/`Decimal`), and reports wrong cases per field, the largest error, the net drift summed over all orders, and failing examples.
- **[`scripts/scan.py`](scripts/scan.py)** finds the leads first: floats carrying money in Python and JS/TS, `FLOAT`/`DOUBLE` money columns in SQL, Prisma and Django/SQLAlchemy, `Decimal(0.1)`, `toFixed(2)`, and splits by division.
- **Rules before code:** Claude writes down your rounding mode, per-line vs per-order rounding and currency decimals, and **asks** when one is unknown, because those are business decisions, not coding ones.

## What Claude does with this skill

1. Scans for money handled with floats and hidden rounding.
2. Writes down the pricing rules (asking you about anything unclear).
3. Writes a harness with an exact reference and runs 10,000 random cases: that's the baseline.
4. Fixes the code: exact types end to end, one explicit rounding function, per-currency decimals, splits that add up.
5. Re-runs until 0 are wrong (with two seeds), and adds the harness to your tests so it stays that way.

If floats are already stored in a production database, it tells you and proposes the migration as a separate step, without running it.

It triggers when code calculates prices, tax, discounts, refunds, invoices, payouts or installments, or when you say things like *"the total is off by a cent"* or *"float or Decimal?"*.

## Install

**Claude Code** (all projects):

```bash
git clone https://github.com/arfin-parween/penny-drift ~/.claude/skills/penny-drift
```

For one project only, clone it into `.claude/skills/penny-drift` inside that project. To update: `git -C ~/.claude/skills/penny-drift pull`

**Claude.ai**: download the repo as a ZIP (Code → Download ZIP) and upload it under Settings → Capabilities → Skills.

## Requirements

Python 3.8+ for the scripts (standard library only). The code under test can be in any language: the harness can call it through a subprocess, CLI or HTTP endpoint. The scanner reads Python, JS/TS, SQL and Prisma.

## License

MIT
