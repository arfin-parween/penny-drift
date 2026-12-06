#!/usr/bin/env python3
"""Run thousands of random cases through money code and count every result that is off by even one cent.

You (or Claude) write a small harness file next to the code under test:

    def generate(rng):        # -> one random case (any object), using rng = random.Random
    def expected(case):       # -> dict of field -> value, computed from the SPEC with exact arithmetic
    def actual(case):         # -> dict of field -> value, from the code under test
    def describe(case):       # optional -> short text shown for failing examples

Values may be Decimal, int, str, float, Fraction, or lists of those. Floats are
read through repr() so you see exactly what the code produced. A case fails
if any field differs at all, or if actual() raises.

The expected() side must be written independently from the code under test
(from the rules, with Decimal or Fraction), or the check proves nothing.

Usage:
  python fuzz.py --harness harness.py [--path DIR ...] [--cases 10000] [--seed 1] [--json out.json]
--path directories are put first on sys.path, so the harness can `import pricing`
from whichever version you point it at. Only the Python standard library is used.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
import sys
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from pathlib import Path


def to_exact(v):
    if isinstance(v, (list, tuple)):
        return [to_exact(x) for x in v]
    if isinstance(v, float):
        return Fraction(Decimal(repr(v)))
    if isinstance(v, (Decimal, int, str)):
        return Fraction(Decimal(v))
    if isinstance(v, Fraction):
        return v
    return v


def fmt(v):
    if isinstance(v, list):
        return "[" + ", ".join(fmt(x) for x in v) + "]"
    if isinstance(v, Fraction):
        d = Decimal(v.numerator) / Decimal(v.denominator)
        return format(d.normalize(), "f")
    return repr(v)


def load_harness(path: Path):
    spec = importlib.util.spec_from_file_location("penny_harness", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name in ("generate", "expected", "actual"):
        if not hasattr(mod, name):
            sys.exit(f"harness is missing {name}()")
    return mod


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--harness", required=True)
    ap.add_argument("--path", action="append", default=[], help="directory to import the code under test from")
    ap.add_argument("--cases", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--examples", type=int, default=5, help="failing examples to show")
    ap.add_argument("--json", dest="json_out")
    args = ap.parse_args()

    for p in reversed(args.path):
        sys.path.insert(0, str(Path(p).resolve()))
    h = load_harness(Path(args.harness).resolve())
    describe = getattr(h, "describe", lambda c: repr(c))

    rng = random.Random(args.seed)
    failed_cases = 0
    field_fail = Counter()
    drift = Counter()  # field -> sum of (actual - expected) over all cases, for scalar fields
    max_err = Counter()
    errors = Counter()
    examples = []

    for _ in range(args.cases):
        case = h.generate(rng)
        exp = {k: to_exact(v) for k, v in h.expected(case).items()}
        try:
            act = {k: to_exact(v) for k, v in h.actual(case).items()}
        except Exception as e:  # the code under test crashed on this input
            failed_cases += 1
            errors[f"{type(e).__name__}: {e}"] += 1
            if len(examples) < args.examples:
                examples.append((describe(case), {"error": f"{type(e).__name__}: {e}"}))
            continue
        bad = {}
        for field, ev in exp.items():
            av = act.get(field)
            if isinstance(ev, Fraction) and isinstance(av, Fraction):
                drift[field] += av - ev
                max_err[field] = max(max_err[field], abs(av - ev))
            if av != ev:
                bad[field] = (av, ev)
                field_fail[field] += 1
        if bad:
            failed_cases += 1
            if len(examples) < args.examples:
                examples.append((describe(case), bad))

    pct = 100 * failed_cases / args.cases
    print(f"{failed_cases:,} of {args.cases:,} cases wrong ({pct:.1f}%)   seed={args.seed}")
    if field_fail:
        print("\nWrong per field:")
        for field, n in field_fail.most_common():
            extra = f"   max error {fmt(max_err[field])}" if max_err[field] else ""
            print(f"  {field:<20}{n:>8,}{extra}")
    nonzero = {f: d for f, d in drift.items() if d}
    if nonzero:
        print("\nNet drift (actual - expected, summed over all cases):")
        for field, d in nonzero.items():
            print(f"  {field:<20}{fmt(d):>12}")
    if errors:
        print("\nCrashes:")
        for msg, n in errors.most_common(5):
            print(f"  {n:>6}x  {msg}")
    if examples:
        print("\nExamples:")
        for desc, bad in examples:
            print(f"  {desc}")
            for field, val in bad.items():
                if field == "error":
                    print(f"      {val}")
                else:
                    print(f"      {field}: got {fmt(val[0])}, expected {fmt(val[1])}")

    if args.json_out:
        Path(args.json_out).write_text(json.dumps({
            "cases": args.cases, "seed": args.seed, "failed": failed_cases,
            "per_field": dict(field_fail), "net_drift": {f: fmt(d) for f, d in nonzero.items()},
        }, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
