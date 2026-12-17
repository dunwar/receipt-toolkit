"""Core receipt math: calculate, verify, and make change.

Pure standard library. All money is handled with :class:`decimal.Decimal`
and rounded half-up to whole cents at each step (line total, discount,
tax, tip), which is how point-of-sale systems and printed receipts do it.
Amounts in returned dictionaries are strings (e.g. ``"12.34"``) so JSON
output never loses a cent to binary floating point.

Calculation order:

1. ``subtotal``  = sum of ``qty * price`` per line (each line rounded).
2. ``discount``  = percent of subtotal, or a fixed amount (capped at subtotal).
3. ``tax``       = tax rate applied to ``subtotal - discount``.
4. ``tip``       = percent of the discounted pre-tax amount by default
   (``tip_base="pre_tax"``), or of the post-tax amount, or a fixed amount.
5. ``total``     = ``subtotal - discount + tax + tip``.
6. ``change``    = ``paid - total`` when ``paid`` is given.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Iterable, Mapping, Optional, Sequence, Union

CENT = Decimal("0.01")
ZERO = Decimal("0.00")

NumberLike = Union[int, float, str, Decimal]

#: Default cash denominations (USD), largest first.
USD_DENOMINATIONS = (
    "100", "50", "20", "10", "5", "1", "0.25", "0.10", "0.05", "0.01",
)


class ReceiptError(ValueError):
    """Raised when receipt input is invalid (bad quantity, rate, ...)."""


def _dec(value: NumberLike, field: str) -> Decimal:
    """Convert user input to Decimal without binary-float surprises."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool) or value is None:
        raise ReceiptError(f"{field} must be a number, got {value!r}")
    try:
        # str() first: Decimal(0.1) is 0.1000000000000000055..., Decimal("0.1") is exact.
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError, AttributeError):
        raise ReceiptError(f"{field} must be a number, got {value!r}") from None


def _round2(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _money(value: Decimal) -> str:
    return str(_round2(value))


def _normalise_items(items: Iterable[Any]) -> list[dict[str, Any]]:
    lines: list[dict[str, Any]] = []
    for i, item in enumerate(items):
        if isinstance(item, Mapping):
            name = str(item.get("name", ""))
            if "qty" not in item or "price" not in item:
                raise ReceiptError(f"items[{i}] needs 'qty' and 'price'")
            qty_raw, price_raw = item["qty"], item["price"]
        elif isinstance(item, (tuple, list)) and len(item) == 3:
            name, qty_raw, price_raw = str(item[0]), item[1], item[2]
        elif isinstance(item, (tuple, list)) and len(item) == 2:
            name, qty_raw, price_raw = "", item[0], item[1]
        else:
            raise ReceiptError(
                f"items[{i}] must be a dict with name/qty/price, got {item!r}"
            )
        qty = _dec(qty_raw, f"items[{i}].qty")
        price = _dec(price_raw, f"items[{i}].price")
        if qty <= 0:
            raise ReceiptError(f"items[{i}].qty must be > 0, got {qty}")
        if price < 0:
            raise ReceiptError(f"items[{i}].price must be >= 0, got {price}")
        lines.append(
            {
                "name": name,
                "qty": str(qty.normalize()) if qty == qty.to_integral() else str(qty),
                "price": _money(price),
                "line_total": _money(qty * price),
            }
        )
    if not lines:
        raise ReceiptError("at least one item is required")
    return lines


def calculate(
    items: Iterable[Any],
    *,
    discount_percent: NumberLike = 0,
    discount_amount: Optional[NumberLike] = None,
    tax_rate: NumberLike = 0,
    tip_percent: NumberLike = 0,
    tip_amount: Optional[NumberLike] = None,
    tip_base: str = "pre_tax",
    paid: Optional[NumberLike] = None,
    currency: str = "USD",
) -> dict[str, Any]:
    """Calculate a receipt breakdown from line items.

    ``items`` is an iterable of dicts ``{"name": ..., "qty": ..., "price": ...}``
    (name optional) or ``(name, qty, price)`` / ``(qty, price)`` tuples.
    Rates are percents: ``tax_rate=8.875`` means 8.875%.

    Returns a JSON-ready dict; every amount is a string with two decimals.
    """
    lines = _normalise_items(items)
    subtotal = sum((Decimal(l["line_total"]) for l in lines), ZERO)

    disc_pct = _dec(discount_percent, "discount_percent")
    if not 0 <= disc_pct <= 100:
        raise ReceiptError(f"discount_percent must be 0-100, got {disc_pct}")
    if discount_amount is not None and disc_pct:
        raise ReceiptError("give discount_percent or discount_amount, not both")
    if discount_amount is not None:
        discount = _round2(_dec(discount_amount, "discount_amount"))
        if discount < 0:
            raise ReceiptError("discount_amount must be >= 0")
        discount = min(discount, subtotal)
    else:
        discount = _round2(subtotal * disc_pct / 100)

    rate = _dec(tax_rate, "tax_rate")
    if rate < 0:
        raise ReceiptError(f"tax_rate must be >= 0, got {rate}")
    taxable = subtotal - discount
    tax = _round2(taxable * rate / 100)

    tip_pct = _dec(tip_percent, "tip_percent")
    if tip_pct < 0:
        raise ReceiptError(f"tip_percent must be >= 0, got {tip_pct}")
    if tip_amount is not None and tip_pct:
        raise ReceiptError("give tip_percent or tip_amount, not both")
    if tip_base not in ("pre_tax", "post_tax"):
        raise ReceiptError(f"tip_base must be 'pre_tax' or 'post_tax', got {tip_base!r}")
    if tip_amount is not None:
        tip = _round2(_dec(tip_amount, "tip_amount"))
        if tip < 0:
            raise ReceiptError("tip_amount must be >= 0")
    else:
        base = taxable if tip_base == "pre_tax" else taxable + tax
        tip = _round2(base * tip_pct / 100)

    total = taxable + tax + tip

    result: dict[str, Any] = {
        "currency": currency,
        "items": lines,
        "subtotal": _money(subtotal),
        "discount": _money(discount),
        "taxable": _money(taxable),
        "tax_rate": str(rate.normalize()) if rate == rate.to_integral() else str(rate),
        "tax": _money(tax),
        "tip": _money(tip),
        "total": _money(total),
    }
    if paid is not None:
        paid_dec = _round2(_dec(paid, "paid"))
        if paid_dec < 0:
            raise ReceiptError("paid must be >= 0")
        change = paid_dec - total
        result["paid"] = _money(paid_dec)
        result["change"] = _money(change)
        result["sufficient"] = change >= 0
    return result


#: Fields verify() can check when present in the claimed receipt.
_CHECKABLE = ("subtotal", "discount", "tax", "tip", "total", "change")


def verify(receipt: Mapping[str, Any], *, tolerance: NumberLike = "0.01") -> dict[str, Any]:
    """Recompute a receipt and compare it against its claimed amounts.

    ``receipt`` is a dict with ``items`` plus any of the calculation inputs
    accepted by :func:`calculate` (``discount_percent``, ``tax_rate``,
    ``tip_percent``, ``paid``, ...) and any claimed results to check
    (``subtotal``, ``discount``, ``tax``, ``tip``, ``total``, ``change``).

    A claimed field matches when it is within ``tolerance`` (default one
    cent) of the recomputed value. Returns ``{"ok": bool, "checked": [...],
    "mismatches": [{field, claimed, computed, difference}], "computed": {...}}``.
    """
    if not isinstance(receipt, Mapping):
        raise ReceiptError("receipt must be a JSON object / dict")
    if "items" not in receipt:
        raise ReceiptError("receipt needs an 'items' list")
    tol = _dec(tolerance, "tolerance")
    if tol < 0:
        raise ReceiptError("tolerance must be >= 0")

    kwargs: dict[str, Any] = {}
    for key in (
        "discount_percent", "discount_amount", "tax_rate",
        "tip_percent", "tip_amount", "tip_base", "paid", "currency",
    ):
        if key in receipt and receipt[key] is not None:
            kwargs[key] = receipt[key]
    computed = calculate(receipt["items"], **kwargs)

    checked: list[str] = []
    mismatches: list[dict[str, str]] = []
    for field in _CHECKABLE:
        if field not in receipt or receipt[field] is None:
            continue
        if field not in computed:
            raise ReceiptError(
                f"cannot check '{field}' without the inputs it depends on "
                f"(change needs 'paid')"
            )
        claimed = _round2(_dec(receipt[field], field))
        actual = Decimal(computed[field])
        checked.append(field)
        if abs(claimed - actual) > tol:
            mismatches.append(
                {
                    "field": field,
                    "claimed": _money(claimed),
                    "computed": _money(actual),
                    "difference": _money(claimed - actual),
                }
            )
    return {
        "ok": not mismatches,
        "checked": checked,
        "mismatches": mismatches,
        "computed": computed,
    }


def make_change(
    total: NumberLike,
    paid: NumberLike,
    denominations: Optional[Sequence[NumberLike]] = None,
) -> dict[str, Any]:
    """Break the change due into cash denominations (greedy, largest first).

    Defaults to USD bills and coins. Pass ``denominations`` (e.g.
    ``[50, 20, 10, 5, 1, 0.5, 0.2, 0.1]`` for EUR-style) to override.
    Raises :class:`ReceiptError` when ``paid`` does not cover ``total``.
    """
    total_dec = _round2(_dec(total, "total"))
    paid_dec = _round2(_dec(paid, "paid"))
    if total_dec < 0 or paid_dec < 0:
        raise ReceiptError("total and paid must be >= 0")
    change = paid_dec - total_dec
    if change < 0:
        raise ReceiptError(
            f"paid {_money(paid_dec)} does not cover total {_money(total_dec)} "
            f"(short {_money(-change)})"
        )
    denoms = sorted(
        {_round2(_dec(d, "denominations")) for d in (denominations or USD_DENOMINATIONS)},
        reverse=True,
    )
    if not denoms or denoms[-1] <= 0:
        raise ReceiptError("denominations must be positive amounts")

    remaining = change
    breakdown: list[dict[str, Any]] = []
    for denom in denoms:
        count = int(remaining // denom)
        if count:
            breakdown.append({"denomination": _money(denom), "count": count})
            remaining -= denom * count
    return {
        "total": _money(total_dec),
        "paid": _money(paid_dec),
        "change": _money(change),
        "breakdown": breakdown,
        "remainder": _money(remaining),
    }
