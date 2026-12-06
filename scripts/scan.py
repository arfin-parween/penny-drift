#!/usr/bin/env python3
"""Find money handled with floating point, hidden rounding and two-decimal assumptions.

A fast first pass that points at code worth testing with fuzz.py. It looks for:
  - money values turned into floats (float(price), parseFloat(amount), Number(total))
  - money stored in FLOAT / DOUBLE / REAL columns or float ORM fields
  - Decimal(0.1)-style construction from a float literal
  - round(x, 2) / toFixed(2) / Math.round(x * 100) / 100 on money
  - splits like total / 3 whose parts may not add back up

Python is analysed with the ast module; JS/TS, SQL and Prisma/ORM schemas with regexes.
Usage:  python scan.py <path> [<path> ...] [--json out.json]
Only the Python standard library is used.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "env", "dist", "build", "__pycache__", ".next", "site-packages"}
MONEY = re.compile(r"price|amount|amt|total|subtotal|cost|fee|tax|vat|discount|balance|payment|payout|refund|"
                   r"charge|salary|wage|revenue|invoice|money|fare|tip|budget|credit|debit", re.I)
# Only at the start of a word part, so "item_count" is excluded but "discount" is not.
NOT_MONEY = re.compile(r"(?<![a-z])(count|qty|quantity|percent|pct|rate|ratio|cents|ms|seconds|tokens|items)(?![a-z])", re.I)


@dataclass
class Finding:
    severity: str
    file: str
    line: int
    message: str


def names_in(node) -> str:
    return " ".join(
        n.id if isinstance(n, ast.Name) else n.attr
        for n in ast.walk(node) if isinstance(n, (ast.Name, ast.Attribute))
    )


def is_money(text: str) -> bool:
    return bool(MONEY.search(text)) and not NOT_MONEY.search(text)


def scan_python(path: Path, rel: str) -> list[Finding]:
    src = path.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(src)
    out = []

    def add(sev, node, msg):
        out.append(Finding(sev, rel, node.lineno, msg))

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
            arg_text = " ".join(names_in(a) for a in node.args)
            if fn == "float" and node.args and is_money(arg_text):
                add("HIGH", node, f"money converted to float: float({ast.unparse(node.args[0])}). Use Decimal or integer cents")
            if fn == "Decimal" and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, float):
                add("HIGH", node, f"Decimal({node.args[0].value!r}) is built from a float and keeps its error; pass a string")
            if fn == "round" and len(node.args) == 2 and is_money(names_in(node.args[0])):
                add("MEDIUM", node, f"{ast.unparse(node)}: on floats this rounds the binary value (round(2.675, 2) == 2.67), "
                                    "and on Decimal it rounds half-to-even. Make the rounding rule explicit")
            if fn in ("FloatField", "Float", "FLOAT", "DOUBLE", "REAL") or (fn == "Column" and "Float" in ast.unparse(node)):
                target = ""
                parent_assign = None
                for p in ast.walk(tree):
                    if isinstance(p, ast.Assign) and node in ast.walk(p.value):
                        parent_assign = p
                        break
                if parent_assign:
                    target = " ".join(ast.unparse(t) for t in parent_assign.targets)
                if is_money(target):
                    add("HIGH", node, f"`{target}` is stored as a float column. Use a decimal/numeric type or integer cents")
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            ttext = " ".join(ast.unparse(t) for t in targets)
            val = node.value
            if val is not None and is_money(ttext):
                if isinstance(val, ast.Constant) and isinstance(val.value, float):
                    add("MEDIUM", node, f"{ttext} = {val.value!r}: money as a float literal")
                if isinstance(val, ast.BinOp) and isinstance(val.op, ast.Div) and is_money(names_in(val.left)) \
                        and not isinstance(val.right, ast.Constant) or (
                        isinstance(val, ast.Call) and getattr(val.func, "id", "") == "round"
                        and val.args and isinstance(val.args[0], ast.BinOp) and isinstance(val.args[0].op, ast.Div)
                        and is_money(names_in(val.args[0].left))):
                    add("MEDIUM", node, f"{ttext}: splitting money by division. Do the parts add back up to the total?")
        if isinstance(node, ast.AnnAssign) and is_money(ast.unparse(node.target)) and ast.unparse(node.annotation) == "float":
            add("MEDIUM", node, f"{ast.unparse(node.target)}: float annotation on a money field")
        if isinstance(node, ast.arg) and node.annotation is not None and is_money(node.arg) and ast.unparse(node.annotation) == "float":
            add("MEDIUM", node, f"parameter `{node.arg}: float` carries money")
    return out


JS_RULES = [
    ("HIGH", re.compile(r"parseFloat\(\s*([\w.$\[\]'\"]+)"), "money parsed with parseFloat({0}). Use integer cents or a decimal library"),
    ("HIGH", re.compile(r"\bNumber\(\s*([\w.$\[\]'\"]+)\s*\)"), "money converted with Number({0})"),
    ("MEDIUM", re.compile(r"([\w.$\]\)]+)\.toFixed\(\s*2\s*\)"), "{0}.toFixed(2) rounds the binary value (1.005.toFixed(2) === '1.00') and assumes 2 decimals"),
    ("MEDIUM", re.compile(r"Math\.round\(\s*([^)]*?)\s*\*\s*100\s*\)\s*/\s*100"), "Math.round({0} * 100) / 100: float rounding, still a float afterwards"),
]
SQL_FLOAT = re.compile(r"^\s*[`\"]?(\w+)[`\"]?\s+(FLOAT|DOUBLE(?: PRECISION)?|REAL)\b", re.I | re.M)
PRISMA_FLOAT = re.compile(r"^\s*(\w+)\s+Float\b", re.M)


def scan_text(path: Path, rel: str) -> list[Finding]:
    text = path.read_text(encoding="utf-8", errors="replace")
    out = []
    if path.suffix in (".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx"):
        for i, line in enumerate(text.splitlines(), 1):
            for sev, rx, msg in JS_RULES:
                for m in rx.finditer(line):
                    if is_money(m.group(1)) or (sev == "MEDIUM" and is_money(line)):
                        out.append(Finding(sev, rel, i, msg.format(m.group(1))))
    if path.suffix == ".sql":
        for m in SQL_FLOAT.finditer(text):
            if is_money(m.group(1)):
                out.append(Finding("HIGH", rel, text[:m.start()].count("\n") + 1,
                                   f"column `{m.group(1)}` is {m.group(2).upper()}. Use NUMERIC/DECIMAL or integer cents"))
    if path.suffix == ".prisma":
        for m in PRISMA_FLOAT.finditer(text):
            if is_money(m.group(1)):
                out.append(Finding("HIGH", rel, text[:m.start()].count("\n") + 1,
                                   f"field `{m.group(1)}` is Float. Use Decimal or Int (cents)"))
    return out


def iter_files(paths):
    for p in map(Path, paths):
        if p.is_file():
            yield p, p.name
            continue
        for f in sorted(p.rglob("*")):
            if f.is_file() and not (set(f.relative_to(p).parts) & SKIP_DIRS):
                yield f, str(f.relative_to(p)).replace("\\", "/")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", dest="json_out")
    args = ap.parse_args()

    findings = []
    for f, rel in iter_files(args.paths):
        if f.suffix == ".py":
            try:
                findings += scan_python(f, rel)
            except SyntaxError as e:
                print(f"skip {rel}: {e}", file=sys.stderr)
        elif f.suffix in (".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".sql", ".prisma"):
            findings += scan_text(f, rel)

    order = {"HIGH": 0, "MEDIUM": 1}
    findings = sorted({(x.file, x.line, x.message): x for x in findings}.values(),
                      key=lambda x: (order[x.severity], x.file, x.line))
    for x in findings:
        print(f"{x.severity:<7}{x.file}:{x.line}  {x.message}")
    high = sum(x.severity == "HIGH" for x in findings)
    print(f"\n{high} high, {len(findings) - high} medium. Leads only: prove each one with fuzz.py before changing code.")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps([asdict(x) for x in findings], indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
