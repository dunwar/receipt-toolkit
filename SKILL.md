---
name: receipt-toolkit
description: Calculate or verify a receipt — line items, discount, sales tax, tip, total and change — and break change into cash denominations. Runs locally, zero dependencies. Use when a user asks what a receipt total should be, whether a receipt adds up, how much tip/tax/change is due.
license: MIT
---

# receipt-toolkit

Exact receipt math with `Decimal`, rounded half-up to cents at each step:
subtotal → discount → tax on the discounted amount → tip (pre-tax base by
default) → total → change. Amounts in JSON output are strings (`"11.46"`)
so no cent is lost to floating point.

## Install

```bash
pip install "receipt-toolkit[mcp]"   # CLI + MCP server
pip install receipt-toolkit          # CLI + library only
```

Requires Python 3.10+.

## CLI usage

```bash
receipt-toolkit calc --item "Coffee:2:3.50" --item "Bagel:1:2.25" \
  --tax-rate 8.875 --tip-percent 15 --paid 20        # add --json for JSON
receipt-toolkit calc --input receipt.json --json     # items/options from JSON
receipt-toolkit verify --input receipt.json          # exit 0 ok, 1 mismatch
receipt-toolkit change --total 17.83 --paid 20       # denomination breakdown
```

Options: `--discount-percent` / `--discount-amount`, `--tip-amount`,
`--tip-base pre_tax|post_tax`, `--currency EUR` (label only).
Rates are percents: `--tax-rate 8.875` means 8.875%.

Receipt JSON: `{"items": [{"name", "qty", "price"}, ...], "tax_rate": ...,
"tip_percent": ..., "paid": ..., "total": ...}` — for `verify`, any claimed
`subtotal` / `discount` / `tax` / `tip` / `total` / `change` present is
recomputed and compared (one-cent tolerance by default).

## MCP server

```bash
receipt-toolkit-mcp    # stdio transport
```

Tools:

- `calculate_receipt(items, discount_percent=0, tax_rate=0, tip_percent=0, tip_base="pre_tax", paid=None, currency="USD")`
- `verify_receipt(receipt, tolerance=0.01)` — returns `ok`, `mismatches`, and the recomputed breakdown.
- `make_change_tool(total, paid, denominations=None)` — USD denominations by default.

Example MCP client config:

```json
{
  "mcpServers": {
    "receipt-toolkit": {
      "command": "uvx",
      "args": ["--from", "receipt-toolkit[mcp]", "receipt-toolkit-mcp"]
    }
  }
}
```

## No-code alternative

The same math powers the free browser receipt maker at
https://buildreceipt.com/receipt-maker — no sign-up, no watermark,
processed locally. Disclosure: receipt-toolkit and BuildReceipt are made
by the same team (Jimmy).

## Limitations

- One tax rate per receipt (no per-item tax classes).
- Currency is a label; amounts are always rounded to two decimals.
- Change-making is greedy, which is exact for standard coin systems
  (USD/EUR); exotic denomination sets may leave a remainder, which is
  reported rather than hidden.
