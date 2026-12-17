"""Tests for the receipt-toolkit CLI (stdlib unittest)."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from receipt_toolkit.cli import main


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestCliCalc(unittest.TestCase):
    def test_calc_json(self):
        code, out, _ = run([
            "calc",
            "--item", "Coffee:2:3.50",
            "--item", "Bagel:1:2.25",
            "--tax-rate", "8.875",
            "--tip-percent", "15",
            "--paid", "20",
            "--json",
        ])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["subtotal"], "9.25")
        self.assertEqual(data["total"], "11.46")
        self.assertEqual(data["change"], "8.54")

    def test_calc_text_output(self):
        code, out, _ = run(["calc", "--item", "Coffee:2:3.50", "--paid", "10"])
        self.assertEqual(code, 0)
        self.assertIn("Coffee", out)
        self.assertIn("TOTAL", out)
        self.assertIn("Change", out)

    def test_calc_item_name_with_colon(self):
        code, out, _ = run(["calc", "--item", "Soup: tomato:1:4.00", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["items"][0]["name"], "Soup: tomato")

    def test_calc_no_items_is_input_error(self):
        code, _, err = run(["calc", "--json"])
        self.assertEqual(code, 2)
        self.assertIn("error", err)


class TestCliVerifyAndChange(unittest.TestCase):
    def _verify(self, receipt, extra=()):
        import tempfile, os
        with tempfile.NamedTemporaryFile(
            "w", suffix=".json", delete=False
        ) as fh:
            json.dump(receipt, fh)
            path = fh.name
        try:
            return run(["verify", "--input", path, *extra])
        finally:
            os.unlink(path)

    def test_verify_ok_exit_0(self):
        code, out, _ = self._verify({
            "items": [{"name": "Coffee", "qty": 2, "price": "3.50"}],
            "total": "7.00",
        })
        self.assertEqual(code, 0)
        self.assertIn("OK", out)

    def test_verify_mismatch_exit_1(self):
        code, out, _ = self._verify({
            "items": [{"name": "Coffee", "qty": 2, "price": "3.50"}],
            "total": "8.00",
        }, extra=["--json"])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertFalse(data["ok"])
        self.assertEqual(data["mismatches"][0]["field"], "total")

    def test_change_json(self):
        code, out, _ = run(["change", "--total", "17.83", "--paid", "20", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["change"], "2.17")
        self.assertEqual(data["breakdown"][0], {"denomination": "1.00", "count": 2})

    def test_change_underpaid_exit_2(self):
        code, _, err = run(["change", "--total", "20", "--paid", "10"])
        self.assertEqual(code, 2)
        self.assertIn("does not cover", err)


if __name__ == "__main__":
    unittest.main()
