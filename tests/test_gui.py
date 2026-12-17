"""Headless tests for the desktop GUI helpers (no tkinter, no display)."""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from receipt_toolkit import ReceiptError, gui  # noqa: E402


class TestGuiHelpers(unittest.TestCase):
    def test_parse_items_text(self):
        items = gui.parse_items_text("Coffee:2:3.50\n\n# note\n1:2.25\n")
        self.assertEqual(
            items,
            [
                {"name": "Coffee", "qty": "2", "price": "3.50"},
                {"name": "", "qty": "1", "price": "2.25"},
            ],
        )
        with self.assertRaises(ReceiptError):
            gui.parse_items_text("   \n")
        with self.assertRaises(ReceiptError):
            gui.parse_items_text("just-a-name\n")

    def test_run_calc_matches_cli_example(self):
        result = gui.run_calc(
            "Coffee:2:3.50\nBagel:1:2.25",
            tax_rate="8.875", tip_percent="15", paid="20",
        )
        self.assertEqual(result["subtotal"], "9.25")
        self.assertEqual(result["tax"], "0.82")
        self.assertEqual(result["tip"], "1.39")
        self.assertEqual(result["total"], "11.46")
        self.assertEqual(result["change"], "8.54")
        text = gui.format_receipt(result)
        self.assertIn("TOTAL", text)
        self.assertIn("11.46", text)
        self.assertIn("Change in cash:", text)

    def test_run_calc_discount_and_tip_amount(self):
        result = gui.run_calc(
            "Widget:2:10.00", discount_amount="5.00", tip_amount="3.00"
        )
        self.assertEqual(result["total"], "18.00")

    def test_run_verify_ok_and_mismatch(self):
        ok = gui.run_verify(json.dumps({
            "items": [{"name": "Coffee", "qty": 2, "price": "3.50"}],
            "total": "7.00",
        }))
        self.assertTrue(ok.startswith("OK: receipt checks out"))
        bad = gui.run_verify(json.dumps({
            "items": [{"qty": 2, "price": "3.50"}], "total": "8.00",
        }))
        self.assertIn("MISMATCH", bad)
        self.assertIn("claimed 8.00, computed 7.00", bad)
        with self.assertRaises(ReceiptError):
            gui.run_verify("not json")

    def test_self_test_and_disclosure_links(self):
        self.assertIn("self-test OK", gui.self_test())
        self.assertEqual(
            gui.RECEIPT_MAKER_URL, "https://buildreceipt.com/receipt-maker"
        )
        self.assertEqual(
            gui.BEST_GENERATOR_URL,
            "https://buildreceipt.com/best-receipt-generator",
        )
        self.assertIn("BuildReceipt", gui.DISCLOSURE)


if __name__ == "__main__":
    unittest.main()
