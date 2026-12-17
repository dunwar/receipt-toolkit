"""Command-line interface for receipt-toolkit.

Examples::

    receipt-toolkit calc --item "Coffee:2:3.50" --item "Bagel:1:2.25" \\
        --tax-rate 8.875 --tip-percent 15 --paid 20
    receipt-toolkit calc --input receipt.json --json
    receipt-toolkit verify --input receipt.json
    receipt-toolkit change --total 17.83 --paid 20

Exit codes: 0 = success (for ``verify``: receipt checks out),
1 = ``verify`` found mismatches, 2 = invalid input.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Optional

from . import __version__
from .core import ReceiptError, calculate, make_change, verify


def _parse_item(spec: str) -> dict[str, Any]:
    """Parse ``name:qty:price`` (or ``qty:price``) into an item dict."""
    parts = spec.rsplit(":", 2)
    if len(parts) == 3:
        name, qty, price = parts
    elif len(parts) == 2:
        name, qty, price = "", parts[0], parts[1]
    else:
        raise ReceiptError(f"--item must look like 'name:qty:price', got {spec!r}")
    return {"name": name.strip(), "qty": qty.strip(), "price": price.strip()}


def _load_input(path: str) -> dict[str, Any]:
    raw = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ReceiptError(f"input is not valid JSON: {exc}") from None
    if not isinstance(data, dict):
        raise ReceiptError("input JSON must be an object")
    return data


def _receipt_kwargs(args: argparse.Namespace) -> dict[str, Any]:
    """Merge --input JSON with explicit flags (flags win)."""
    data: dict[str, Any] = _load_input(args.input) if args.input else {}
    items = [_parse_item(s) for s in args.item] if args.item else data.get("items")
    if not items:
        raise ReceiptError("no items: pass --item 'name:qty:price' or --input with items")
    kwargs: dict[str, Any] = {"items": items}
    for key in (
        "discount_percent", "discount_amount", "tax_rate",
        "tip_percent", "tip_amount", "tip_base", "paid", "currency",
    ):
        flag = getattr(args, key, None)
        if flag is not None:
            kwargs[key] = flag
        elif key in data and data[key] is not None:
            kwargs[key] = data[key]
    return kwargs


def _print_receipt(result: dict[str, Any]) -> None:
    cur = result["currency"]
    width = 38
    print(f"Receipt ({cur})")
    print("-" * width)
    for line in result["items"]:
        label = line["name"] or "item"
        print(f"{label}  x{line['qty']} @ {line['price']}")
        print(f"{'':>{width - len(line['line_total'])}}{line['line_total']}")
    print("-" * width)

    def row(label: str, value: str) -> None:
        print(f"{label:<{width - len(value)}}{value}")

    row("Subtotal", result["subtotal"])
    if result["discount"] != "0.00":
        row("Discount", f"-{result['discount']}")
    if result["tax"] != "0.00":
        row(f"Tax ({result['tax_rate']}%)", result["tax"])
    if result["tip"] != "0.00":
        row("Tip", result["tip"])
    row("TOTAL", result["total"])
    if "paid" in result:
        row("Paid", result["paid"])
        row("Change" if result["sufficient"] else "Short by",
            result["change"].lstrip("-"))


def _cmd_calc(args: argparse.Namespace) -> int:
    result = calculate(**_receipt_kwargs(args))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        _print_receipt(result)
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    data = _load_input(args.input)
    outcome = verify(data, tolerance=args.tolerance)
    if args.json:
        print(json.dumps(outcome, indent=2))
    elif outcome["ok"]:
        checked = ", ".join(outcome["checked"]) or "nothing claimed"
        print(f"OK: receipt checks out (verified: {checked}); "
              f"total {outcome['computed']['total']} {outcome['computed']['currency']}")
    else:
        print("MISMATCH: claimed amounts do not add up:")
        for m in outcome["mismatches"]:
            print(f"  {m['field']}: claimed {m['claimed']}, "
                  f"computed {m['computed']} (difference {m['difference']})")
    return 0 if outcome["ok"] else 1


def _cmd_change(args: argparse.Namespace) -> int:
    denoms = None
    if args.denominations:
        denoms = [d.strip() for d in args.denominations.split(",") if d.strip()]
    result = make_change(args.total, args.paid, denoms)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Change due: {result['change']}")
        for part in result["breakdown"]:
            print(f"  {part['count']} x {part['denomination']}")
        if result["remainder"] != "0.00":
            print(f"  remainder not payable in these denominations: {result['remainder']}")
    return 0


def _add_receipt_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--item", action="append", default=[],
                        metavar="NAME:QTY:PRICE",
                        help="line item, repeatable, e.g. --item 'Coffee:2:3.50'")
    parser.add_argument("--input", metavar="FILE",
                        help="JSON file with items and options ('-' for stdin)")
    parser.add_argument("--discount-percent", type=str, default=None)
    parser.add_argument("--discount-amount", type=str, default=None)
    parser.add_argument("--tax-rate", type=str, default=None,
                        help="sales tax percent, e.g. 8.875")
    parser.add_argument("--tip-percent", type=str, default=None)
    parser.add_argument("--tip-amount", type=str, default=None)
    parser.add_argument("--tip-base", choices=["pre_tax", "post_tax"], default=None,
                        help="tip percent base (default: pre_tax)")
    parser.add_argument("--paid", type=str, default=None,
                        help="amount handed over; enables change calculation")
    parser.add_argument("--currency", default=None, help="currency code label (default USD)")
    parser.add_argument("--json", action="store_true", help="output JSON")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="receipt-toolkit",
        description="Calculate and verify receipts: items, discount, tax, "
                    "tip, total and change. Pure Python, no dependencies.",
    )
    parser.add_argument("--version", action="version",
                        version=f"receipt-toolkit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_calc = sub.add_parser("calc", help="calculate a receipt breakdown")
    _add_receipt_args(p_calc)
    p_calc.set_defaults(func=_cmd_calc)

    p_verify = sub.add_parser(
        "verify", help="recompute a receipt JSON and check its claimed amounts")
    p_verify.add_argument("--input", required=True, metavar="FILE",
                          help="receipt JSON file ('-' for stdin)")
    p_verify.add_argument("--tolerance", default="0.01",
                          help="allowed difference per field (default 0.01)")
    p_verify.add_argument("--json", action="store_true", help="output JSON")
    p_verify.set_defaults(func=_cmd_verify)

    p_change = sub.add_parser("change", help="break change into cash denominations")
    p_change.add_argument("--total", required=True)
    p_change.add_argument("--paid", required=True)
    p_change.add_argument("--denominations", default=None,
                          help="comma-separated, e.g. '20,10,5,1,0.25,0.1,0.05,0.01' "
                               "(default: USD)")
    p_change.add_argument("--json", action="store_true", help="output JSON")
    p_change.set_defaults(func=_cmd_change)
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ReceiptError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
