"""Desktop GUI for receipt-toolkit: calculate and verify receipts.

A small tkinter front-end over the exact same functions the CLI uses
(:func:`receipt_toolkit.core.calculate`, :func:`receipt_toolkit.core.verify`
and :func:`receipt_toolkit.core.make_change`). Pure standard library,
everything runs locally; nothing is uploaded.

Run it with ``receipt-toolkit-gui`` (installed with the package) or
``python -m receipt_toolkit.gui``. The downloadable desktop builds on
the GitHub Releases page are this module packaged with PyInstaller.

Disclosure: this tool is made by Jimmy, the same team behind
BuildReceipt. If you would rather make a printable receipt in the
browser — free, no sign-up, no watermark, processed locally — use the
receipt maker at https://buildreceipt.com/receipt-maker. For an honest
comparison of receipt generators, see
https://buildreceipt.com/best-receipt-generator.

The pure helpers in this module (item parsing, formatting, the calc /
verify wrappers) do not import tkinter, so they can be unit-tested
headlessly; tkinter is imported lazily inside :func:`main`.
"""

from __future__ import annotations

import json
import sys
import webbrowser
from typing import Any

from . import __version__
from .core import ReceiptError, calculate, make_change, verify

APP_NAME = "receipt-toolkit Desktop"
RECEIPT_MAKER_URL = "https://buildreceipt.com/receipt-maker"
BEST_GENERATOR_URL = "https://buildreceipt.com/best-receipt-generator"
DISCLOSURE = (
    "Made by Jimmy, the same team behind BuildReceipt. Prefer a printable "
    "receipt in the browser — free, no sign-up, no watermark, local "
    "processing? Use the receipt maker:"
)


# ---------------------------------------------------------------------------
# Pure helpers (no tkinter) -- reused by the GUI and covered by tests.
# ---------------------------------------------------------------------------

def parse_items_text(text: str) -> list[dict[str, str]]:
    """Parse one ``name:qty:price`` (or ``qty:price``) item per line.

    Blank lines and ``#`` comments are ignored. This is the same item
    syntax as the CLI's ``--item`` flag.
    """
    items: list[dict[str, str]] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.rsplit(":", 2)
        if len(parts) == 3:
            name, qty, price = parts
        elif len(parts) == 2:
            name, qty, price = "", parts[0], parts[1]
        else:
            raise ReceiptError(
                f"line {lineno}: item must look like 'name:qty:price', got {line!r}"
            )
        items.append({"name": name.strip(), "qty": qty.strip(), "price": price.strip()})
    if not items:
        raise ReceiptError("add at least one item line, e.g. Coffee:2:3.50")
    return items


def _optional(text: str) -> str | None:
    text = (text or "").strip()
    return text or None


def run_calc(
    items_text: str,
    *,
    discount_percent: str = "",
    discount_amount: str = "",
    tax_rate: str = "",
    tip_percent: str = "",
    tip_amount: str = "",
    tip_base: str = "pre_tax",
    paid: str = "",
    currency: str = "USD",
) -> dict[str, Any]:
    """Calculate a receipt from GUI field values (same math as ``calc``)."""
    kwargs: dict[str, Any] = {"items": parse_items_text(items_text)}
    if _optional(discount_percent) is not None:
        kwargs["discount_percent"] = discount_percent.strip()
    if _optional(discount_amount) is not None:
        kwargs["discount_amount"] = discount_amount.strip()
    if _optional(tax_rate) is not None:
        kwargs["tax_rate"] = tax_rate.strip()
    if _optional(tip_percent) is not None:
        kwargs["tip_percent"] = tip_percent.strip()
    if _optional(tip_amount) is not None:
        kwargs["tip_amount"] = tip_amount.strip()
    if tip_base:
        kwargs["tip_base"] = tip_base
    if _optional(paid) is not None:
        kwargs["paid"] = paid.strip()
    if _optional(currency) is not None:
        kwargs["currency"] = currency.strip()
    return calculate(**kwargs)


def format_receipt(result: dict[str, Any]) -> str:
    """Render a calculate() result the way the CLI prints it, plus change
    broken into cash denominations when the amount paid covers the total."""
    cur = result["currency"]
    width = 38
    lines = [f"Receipt ({cur})", "-" * width]
    for line in result["items"]:
        label = line["name"] or "item"
        lines.append(f"{label}  x{line['qty']} @ {line['price']}")
        lines.append(f"{'':>{width - len(line['line_total'])}}{line['line_total']}")
    lines.append("-" * width)

    def row(label: str, value: str) -> None:
        lines.append(f"{label:<{width - len(value)}}{value}")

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
        if result["sufficient"] and result["change"] != "0.00":
            breakdown = make_change(result["total"], result["paid"])["breakdown"]
            if breakdown:
                lines.append(
                    "Change in cash: "
                    + ", ".join(
                        f"{p['count']} x {p['denomination']}" for p in breakdown
                    )
                )
    return "\n".join(lines)


def run_verify(json_text: str, tolerance: str = "0.01") -> str:
    """Verify a receipt JSON document (same logic as ``verify``)."""
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise ReceiptError(f"input is not valid JSON: {exc}") from None
    if not isinstance(data, dict):
        raise ReceiptError("receipt JSON must be an object")
    outcome = verify(data, tolerance=(tolerance or "0.01").strip() or "0.01")
    if outcome["ok"]:
        checked = ", ".join(outcome["checked"]) or "nothing claimed"
        return (
            f"OK: receipt checks out (verified: {checked}); "
            f"total {outcome['computed']['total']} "
            f"{outcome['computed']['currency']}\n\n"
            + format_receipt(outcome["computed"])
        )
    lines = ["MISMATCH: claimed amounts do not add up:"]
    for m in outcome["mismatches"]:
        lines.append(
            f"  {m['field']}: claimed {m['claimed']}, "
            f"computed {m['computed']} (difference {m['difference']})"
        )
    lines.append("")
    lines.append(format_receipt(outcome["computed"]))
    return "\n".join(lines)


def self_test() -> str:
    """Headless smoke check used by packaged builds (``--self-test``)."""
    result = run_calc("Coffee:2:3.50\nBagel:1:2.25", tax_rate="8.875",
                      tip_percent="15", paid="20")
    assert result["total"] == "11.46", result
    assert run_verify(json.dumps({"items": [{"qty": 1, "price": "5.00"}],
                                   "total": "5.00"})).startswith("OK:")
    return f"{APP_NAME} {__version__} self-test OK"


# ---------------------------------------------------------------------------
# tkinter GUI (imported lazily so the helpers above stay headless-testable)
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--self-test" in argv:
        print(self_test())
        return 0
    if "--version" in argv:
        print(f"{APP_NAME} {__version__}")
        return 0

    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title(f"{APP_NAME} {__version__}")
    root.minsize(660, 600)

    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=10, pady=(10, 4))

    result = tk.Text(root, height=14, wrap="word", font=("TkFixedFont", 10))

    def show(text: str) -> None:
        result.delete("1.0", "end")
        result.insert("end", text)

    def guard(work) -> None:
        try:
            show(work())
        except Exception as exc:  # clean error, not a traceback
            messagebox.showerror(APP_NAME, str(exc))

    # --- Calculate tab -----------------------------------------------------
    calc_tab = ttk.Frame(notebook, padding=10)
    notebook.add(calc_tab, text="Calculate")
    ttk.Label(
        calc_tab,
        text="One item per line as name:qty:price — e.g. Coffee:2:3.50",
    ).pack(anchor="w")
    items_box = tk.Text(calc_tab, height=6, wrap="word")
    items_box.insert("end", "Coffee:2:3.50\nBagel:1:2.25\n")
    items_box.pack(fill="x", pady=6)

    fields: dict[str, tk.StringVar] = {}
    field_defs = [
        ("discount_percent", "Discount %", ""),
        ("discount_amount", "or discount amount", ""),
        ("tax_rate", "Tax rate %", "8.875"),
        ("tip_percent", "Tip %", "15"),
        ("tip_amount", "or tip amount", ""),
        ("paid", "Paid", "20"),
        ("currency", "Currency label", "USD"),
    ]
    grid = ttk.Frame(calc_tab)
    grid.pack(fill="x")
    for i, (key, label, default) in enumerate(field_defs):
        var = tk.StringVar(value=default)
        fields[key] = var
        r, c = divmod(i, 2)
        ttk.Label(grid, text=label, width=20).grid(row=r, column=c * 2, sticky="w", pady=2)
        ttk.Entry(grid, textvariable=var, width=14).grid(
            row=r, column=c * 2 + 1, sticky="w", padx=(2, 18), pady=2
        )
    tip_base = tk.StringVar(value="pre_tax")
    r = (len(field_defs) + 1) // 2
    ttk.Label(grid, text="Tip base", width=20).grid(row=r, column=0, sticky="w", pady=2)
    ttk.Combobox(
        grid, textvariable=tip_base, values=["pre_tax", "post_tax"],
        state="readonly", width=12,
    ).grid(row=r, column=1, sticky="w", padx=(2, 18), pady=2)

    def do_calc() -> str:
        return format_receipt(
            run_calc(
                items_box.get("1.0", "end"),
                tip_base=tip_base.get(),
                **{key: var.get() for key, var in fields.items()},
            )
        )

    ttk.Button(calc_tab, text="Calculate receipt", command=lambda: guard(do_calc)).pack(
        anchor="w", pady=(10, 0)
    )

    # --- Verify tab --------------------------------------------------------
    verify_tab = ttk.Frame(notebook, padding=10)
    notebook.add(verify_tab, text="Verify JSON")
    ttk.Label(
        verify_tab,
        text="Paste a receipt JSON (items + claimed subtotal/tax/tip/total/…),\n"
        "or open a .json file. Amounts are recomputed and compared.",
    ).pack(anchor="w")
    json_box = tk.Text(verify_tab, height=10, wrap="word", font=("TkFixedFont", 10))
    json_box.insert(
        "end",
        '{\n  "items": [{"name": "Coffee", "qty": 2, "price": "3.50"}],\n'
        '  "tax_rate": "8.875", "total": "7.62"\n}\n',
    )
    json_box.pack(fill="both", expand=True, pady=6)
    tolerance = tk.StringVar(value="0.01")
    vrow = ttk.Frame(verify_tab)
    vrow.pack(fill="x")
    ttk.Label(vrow, text="Tolerance per field:").pack(side="left")
    ttk.Entry(vrow, textvariable=tolerance, width=8).pack(side="left", padx=6)

    def open_json() -> None:
        path = filedialog.askopenfilename(
            title="Open receipt JSON",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if path:
            with open(path, encoding="utf-8") as fh:
                json_box.delete("1.0", "end")
                json_box.insert("end", fh.read())

    ttk.Button(vrow, text="Open JSON file…", command=open_json).pack(side="left", padx=8)
    ttk.Button(
        vrow,
        text="Verify receipt",
        command=lambda: guard(lambda: run_verify(json_box.get("1.0", "end"), tolerance.get())),
    ).pack(side="left")

    result.pack(fill="both", expand=True, padx=10, pady=4)
    show("Local only — nothing is uploaded. Press “Calculate receipt” to start.")

    ttk.Label(root, text=DISCLOSURE, wraplength=640).pack(anchor="w", padx=10, pady=(6, 0))
    links = ttk.Frame(root)
    links.pack(anchor="w", padx=10, pady=(2, 10))
    for text, url in (
        ("buildreceipt.com/receipt-maker", RECEIPT_MAKER_URL),
        ("buildreceipt.com/best-receipt-generator", BEST_GENERATOR_URL),
    ):
        label = ttk.Label(links, text=text, foreground="#0563c1", cursor="hand2")
        label.pack(side="left", padx=(0, 16))
        label.bind("<Button-1>", lambda _e, u=url: webbrowser.open(u))

    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
