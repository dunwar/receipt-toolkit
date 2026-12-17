"""receipt-toolkit: calculate and verify receipts, pure standard library.

>>> from receipt_toolkit import calculate
>>> r = calculate([{"name": "Coffee", "qty": 2, "price": "3.50"}],
...               tax_rate="8.875", tip_percent=15, paid=10)
>>> r["total"], r["change"]
('8.67', '1.33')
"""

from .core import ReceiptError, calculate, make_change, verify

__version__ = "0.1.0"
__all__ = ["calculate", "verify", "make_change", "ReceiptError", "__version__"]
