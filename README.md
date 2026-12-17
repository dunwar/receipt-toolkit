# receipt-toolkit

<!-- mcp-name: io.github.dunwar/receipt-toolkit -->

Calculate and verify receipts from the command line or from Python:
line items (`qty × price`), discount, sales tax, tip, total, and change.
Pure standard-library Python — **zero dependencies** — with an optional
[MCP](https://modelcontextprotocol.io) server so AI agents can do the same
math without guessing.

All money is computed with `Decimal` and rounded half-up to whole cents at
each step, the way point-of-sale systems and printed receipts do it.
Amounts in JSON output are strings (`"11.46"`) so no cent is ever lost to
binary floating point.

> Disclosure: this tool is made by **Jimmy**, the same team behind
> [BuildReceipt](https://buildreceipt.com). If you would rather make a
> printable receipt in the browser — free, no sign-up, no watermark,
> processed locally — use the
> [receipt maker](https://buildreceipt.com/receipt-maker). For an honest
> comparison of receipt generators, see
> [best receipt generator](https://buildreceipt.com/best-receipt-generator).

## Install

```bash
pip install receipt-toolkit          # CLI + library
pip install "receipt-toolkit[mcp]"   # + MCP server
```

Requires Python 3.10+.

## CLI

Calculate a receipt:

```bash
receipt-toolkit calc \
  --item "Coffee:2:3.50" \
  --item "Bagel:1:2.25" \
  --tax-rate 8.875 \
  --tip-percent 15 \
  --paid 20
```

```
Receipt (USD)
--------------------------------------
Coffee  x2 @ 3.50
                                  7.00
Bagel  x1 @ 2.25
                                  2.25
--------------------------------------
Subtotal                          9.25
Tax (8.875%)                      0.82
Tip                               1.39
TOTAL                            11.46
Paid                             20.00
Change                            8.54
```

Add `--json` for machine-readable output. Other options:
`--discount-percent` / `--discount-amount`, `--tip-amount`,
`--tip-base pre_tax|post_tax` (default `pre_tax`: tip on the discounted
pre-tax amount), `--currency EUR` (label only), and
`--input receipt.json` to read items and options from a JSON file
(`-` for stdin); explicit flags override the file.

Verify that a receipt's claimed amounts actually add up
(exit code 0 = checks out, 1 = mismatch, 2 = invalid input):

```bash
receipt-toolkit verify --input receipt.json
# OK: receipt checks out (verified: subtotal, tax, tip, total, change); total 11.46 USD
```

Break change into cash denominations:

```bash
receipt-toolkit change --total 17.83 --paid 20
# Change due: 2.17
#   2 x 1.00
#   1 x 0.10
#   1 x 0.05
#   2 x 0.01
```

`--denominations "50,20,10,5,1,0.5,0.2,0.1"` overrides the default USD set.

### Receipt JSON format

```json
{
  "items": [
    {"name": "Coffee", "qty": 2, "price": "3.50"},
    {"name": "Bagel", "qty": 1, "price": "2.25"}
  ],
  "tax_rate": "8.875",
  "tip_percent": 15,
  "paid": 20,
  "subtotal": "9.25",
  "tax": "0.82",
  "tip": "1.39",
  "total": "11.46",
  "change": "8.54"
}
```

For `calc`, the claimed amounts (`subtotal`, `tax`, ...) are ignored.
For `verify`, every claimed field present is recomputed and compared
(within a one-cent tolerance by default; `--tolerance 0` for exact).

### Order of operations

1. **Subtotal** — sum of `qty × price`, each line rounded to cents.
2. **Discount** — percent of subtotal, or a fixed amount capped at subtotal.
3. **Tax** — rate applied to the discounted amount.
4. **Tip** — percent of the discounted pre-tax amount (or post-tax with
   `--tip-base post_tax`), or a fixed amount.
5. **Total** — `subtotal − discount + tax + tip`.
6. **Change** — `paid − total` when `paid` is given.

## Python library

```python
from receipt_toolkit import calculate, verify, make_change

result = calculate(
    [{"name": "Coffee", "qty": 2, "price": "3.50"}],
    tax_rate="8.875", tip_percent=15, paid=10,
)
result["total"]   # "8.67"
result["change"]  # "1.33"

outcome = verify({"items": [{"qty": 2, "price": "3.50"}], "total": "8.00"})
outcome["ok"]          # False
outcome["mismatches"]  # [{"field": "total", "claimed": "8.00",
                       #   "computed": "7.00", "difference": "1.00"}]

make_change("17.83", 20)["breakdown"]
# [{"denomination": "1.00", "count": 2}, {"denomination": "0.10", "count": 1},
#  {"denomination": "0.05", "count": 1}, {"denomination": "0.01", "count": 2}]
```

## Desktop app (GUI)

Prefer clicking to typing? Download the desktop build for your OS from
the [latest GitHub Release](https://github.com/dunwar/receipt-toolkit/releases/latest)
— no Python needed:

| OS | Asset | Run |
| --- | --- | --- |
| Windows | `receipt-toolkit-desktop-windows.zip` | Unzip, run `receipt-toolkit-desktop.exe` |
| macOS | `receipt-toolkit-desktop-macos.zip` | Unzip, open `receipt-toolkit-desktop.app` |
| Linux | `receipt-toolkit-desktop-linux.zip` | Unzip, `chmod +x receipt-toolkit-desktop`, run it |

The window has a **Calculate** tab (items as `name:qty:price`, one per
line, plus discount / tax / tip / paid / currency) and a **Verify JSON**
tab (paste or open a receipt JSON and check its claimed amounts), using
the exact same `Decimal` math as the CLI. Everything runs locally;
nothing is uploaded.

The builds are unsigned, so Windows SmartScreen may warn ("More info" →
"Run anyway") and macOS Gatekeeper may require right-click → "Open" the
first time. Prefer to build it yourself, or run the GUI from source?

```bash
pip install .             # from a clone of this repo
receipt-toolkit-gui       # or: python -m receipt_toolkit.gui

pip install pyinstaller   # build the standalone app yourself
pyinstaller --onefile --windowed --name receipt-toolkit-desktop desktop_main.py
```

> Disclosure: this tool is made by **Jimmy**, the same team behind
> [BuildReceipt](https://buildreceipt.com). If you would rather make a
> printable receipt in the browser — free, no sign-up, no watermark,
> processed locally — use the
> [receipt maker](https://buildreceipt.com/receipt-maker). For an honest
> comparison of receipt generators, see
> [best receipt generator](https://buildreceipt.com/best-receipt-generator).

## MCP server

```bash
pip install "receipt-toolkit[mcp]"
receipt-toolkit-mcp    # stdio transport
```

Tools: `calculate_receipt`, `verify_receipt`, `make_change_tool`.
Example client config:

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

Or with Docker:

```bash
docker build -t receipt-toolkit .
docker run -i --rm receipt-toolkit
```

Everything runs locally — no uploads, no network calls, no account.

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).

— Jimmy

## GitHub Action

Verify a receipt JSON in CI (the job fails when the amounts do not add up):

```yaml
- uses: dunwar/receipt-toolkit@v0.1.0
  with:
    args: "verify --input receipt.json"
```

## npm

```bash
npx receipt-toolkit calc --item "Coffee:2:3.50" --tax-rate 8.875 --json
```

The npm package is a Node wrapper around this Python CLI (Python 3.10+
required); see [`npm/`](npm/).
