"""MCP stdio server exposing receipt-toolkit's calculate/verify/change.

Run it with::

    receipt-toolkit-mcp          # console script (needs the [mcp] extra)
    python -m receipt_toolkit.mcp_server

Everything runs locally: no uploads, no network calls, no account. The
same math powers the free browser receipt maker at
https://buildreceipt.com/receipt-maker (also processed locally there).
"""

from __future__ import annotations

from typing import Any, Optional

from mcp.server.fastmcp import FastMCP

from .core import calculate, make_change, verify

mcp = FastMCP("receipt-toolkit")


@mcp.tool()
def calculate_receipt(
    items: list[dict[str, Any]],
    discount_percent: float = 0,
    tax_rate: float = 0,
    tip_percent: float = 0,
    tip_base: str = "pre_tax",
    paid: Optional[float] = None,
    currency: str = "USD",
) -> dict[str, Any]:
    """Calculate a receipt: subtotal, discount, tax, tip, total and change.

    items is a list of {"name": str, "qty": number, "price": number}.
    Rates are percents (tax_rate=8.875 means 8.875%). Order of operations:
    subtotal, then discount, tax on the discounted amount, tip on the
    discounted pre-tax amount (tip_base="pre_tax", the default) or post-tax
    amount. Money is computed with Decimal and rounded half-up to cents;
    amounts come back as strings like "12.34". Pass paid to also get change.
    """
    return calculate(
        items,
        discount_percent=discount_percent,
        tax_rate=tax_rate,
        tip_percent=tip_percent,
        tip_base=tip_base,
        paid=paid,
        currency=currency,
    )


@mcp.tool()
def verify_receipt(receipt: dict[str, Any], tolerance: float = 0.01) -> dict[str, Any]:
    """Check whether a receipt's claimed amounts actually add up.

    receipt needs "items" ([{"name", "qty", "price"}, ...]) plus the inputs
    used (discount_percent / discount_amount, tax_rate, tip_percent /
    tip_amount, tip_base, paid) and any claimed results to check
    (subtotal, discount, tax, tip, total, change). Returns ok=true when
    every claimed field is within tolerance of the recomputed value, plus
    the list of mismatches and the full recomputed breakdown.
    """
    return verify(receipt, tolerance=tolerance)


@mcp.tool()
def make_change_tool(
    total: float,
    paid: float,
    denominations: Optional[list[float]] = None,
) -> dict[str, Any]:
    """Break the change due (paid - total) into cash denominations.

    Defaults to USD bills and coins; pass denominations to override
    (e.g. [50, 20, 10, 5, 1, 0.5, 0.2, 0.1] for EUR-style cash).
    """
    return make_change(total, paid, denominations)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
