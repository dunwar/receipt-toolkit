"""Tests for receipt_toolkit.core (stdlib unittest, no dependencies)."""

import json
import unittest

from receipt_toolkit import ReceiptError, calculate, make_change, verify

COFFEE_SHOP = [
    {"name": "Coffee", "qty": 2, "price": "3.50"},
    {"name": "Bagel", "qty": 1, "price": "2.25"},
]


class TestCalculate(unittest.TestCase):
    def test_basic_subtotal_and_total(self):
        r = calculate(COFFEE_SHOP)
        self.assertEqual(r["subtotal"], "9.25")
        self.assertEqual(r["discount"], "0.00")
        self.assertEqual(r["tax"], "0.00")
        self.assertEqual(r["tip"], "0.00")
        self.assertEqual(r["total"], "9.25")
        self.assertEqual(r["items"][0]["line_total"], "7.00")
        self.assertNotIn("change", r)

    def test_tax_tip_and_change(self):
        # subtotal 9.25; tax 8.875% of 9.25 = 0.8209375 -> 0.82
        # tip 15% pre-tax = 1.3875 -> 1.39; total 9.25+0.82+1.39 = 11.46
        r = calculate(COFFEE_SHOP, tax_rate="8.875", tip_percent=15, paid=20)
        self.assertEqual(r["tax"], "0.82")
        self.assertEqual(r["tip"], "1.39")
        self.assertEqual(r["total"], "11.46")
        self.assertEqual(r["change"], "8.54")
        self.assertTrue(r["sufficient"])

    def test_discount_percent_applies_before_tax(self):
        # subtotal 100, 10% off -> taxable 90, tax 10% -> 9, total 99
        r = calculate([{"name": "X", "qty": 1, "price": 100}],
                      discount_percent=10, tax_rate=10)
        self.assertEqual(r["discount"], "10.00")
        self.assertEqual(r["taxable"], "90.00")
        self.assertEqual(r["tax"], "9.00")
        self.assertEqual(r["total"], "99.00")

    def test_discount_amount_capped_at_subtotal(self):
        r = calculate([{"qty": 1, "price": "5.00"}], discount_amount=99, tax_rate=10)
        self.assertEqual(r["discount"], "5.00")
        self.assertEqual(r["total"], "0.00")

    def test_tip_post_tax_base(self):
        # subtotal 100, tax 10 -> post-tax base 110, tip 10% -> 11
        r = calculate([{"qty": 1, "price": 100}], tax_rate=10,
                      tip_percent=10, tip_base="post_tax")
        self.assertEqual(r["tip"], "11.00")
        self.assertEqual(r["total"], "121.00")

    def test_tip_amount_and_discount_amount(self):
        r = calculate([{"qty": 2, "price": "10.00"}],
                      discount_amount="5.00", tip_amount="3.00")
        self.assertEqual(r["total"], "18.00")

    def test_half_up_rounding_not_bankers(self):
        # 1 x 2.345 -> 2.35 with half-up (banker's would give 2.34)
        r = calculate([{"qty": 1, "price": "2.345"}])
        self.assertEqual(r["subtotal"], "2.35")
        # tax: 10.00 * 8.25% = 0.825 -> 0.83 half-up
        r = calculate([{"qty": 1, "price": "10.00"}], tax_rate="8.25")
        self.assertEqual(r["tax"], "0.83")

    def test_float_inputs_do_not_leak_binary_error(self):
        r = calculate([{"qty": 3, "price": 0.1}])
        self.assertEqual(r["subtotal"], "0.30")

    def test_fractional_qty_for_weighed_goods(self):
        r = calculate([{"name": "Apples", "qty": "1.5", "price": "2.00"}])
        self.assertEqual(r["subtotal"], "3.00")
        self.assertEqual(r["items"][0]["qty"], "1.5")

    def test_tuple_items(self):
        r = calculate([("Coffee", 2, "3.50"), (1, "2.25")])
        self.assertEqual(r["subtotal"], "9.25")

    def test_insufficient_payment(self):
        r = calculate(COFFEE_SHOP, paid=5)
        self.assertEqual(r["change"], "-4.25")
        self.assertFalse(r["sufficient"])

    def test_currency_label(self):
        r = calculate(COFFEE_SHOP, currency="EUR")
        self.assertEqual(r["currency"], "EUR")

    def test_result_is_json_serialisable(self):
        r = calculate(COFFEE_SHOP, tax_rate=8, tip_percent=10, paid=20)
        json.dumps(r)  # must not raise

    def test_invalid_inputs(self):
        with self.assertRaises(ReceiptError):
            calculate([])
        with self.assertRaises(ReceiptError):
            calculate([{"qty": 0, "price": 1}])
        with self.assertRaises(ReceiptError):
            calculate([{"qty": 1, "price": -1}])
        with self.assertRaises(ReceiptError):
            calculate([{"qty": 1}])  # missing price
        with self.assertRaises(ReceiptError):
            calculate(COFFEE_SHOP, discount_percent=101)
        with self.assertRaises(ReceiptError):
            calculate(COFFEE_SHOP, discount_percent=10, discount_amount=1)
        with self.assertRaises(ReceiptError):
            calculate(COFFEE_SHOP, tip_percent=10, tip_amount=1)
        with self.assertRaises(ReceiptError):
            calculate(COFFEE_SHOP, tax_rate=-1)
        with self.assertRaises(ReceiptError):
            calculate(COFFEE_SHOP, tip_base="whatever")
        with self.assertRaises(ReceiptError):
            calculate([{"qty": "two", "price": 1}])


class TestVerify(unittest.TestCase):
    def _receipt(self, **overrides):
        receipt = {
            "items": COFFEE_SHOP,
            "tax_rate": "8.875",
            "tip_percent": 15,
            "paid": 20,
            "subtotal": "9.25",
            "tax": "0.82",
            "tip": "1.39",
            "total": "11.46",
            "change": "8.54",
        }
        receipt.update(overrides)
        return receipt

    def test_correct_receipt_passes(self):
        outcome = verify(self._receipt())
        self.assertTrue(outcome["ok"])
        self.assertEqual(outcome["mismatches"], [])
        self.assertEqual(set(outcome["checked"]),
                         {"subtotal", "tax", "tip", "total", "change"})

    def test_wrong_total_is_flagged(self):
        outcome = verify(self._receipt(total="12.46"))
        self.assertFalse(outcome["ok"])
        self.assertEqual(len(outcome["mismatches"]), 1)
        m = outcome["mismatches"][0]
        self.assertEqual(m["field"], "total")
        self.assertEqual(m["claimed"], "12.46")
        self.assertEqual(m["computed"], "11.46")
        self.assertEqual(m["difference"], "1.00")

    def test_one_cent_rounding_difference_tolerated(self):
        outcome = verify(self._receipt(tax="0.83"))  # computed 0.82
        self.assertTrue(outcome["ok"])

    def test_zero_tolerance_catches_one_cent(self):
        outcome = verify(self._receipt(tax="0.83"), tolerance=0)
        self.assertFalse(outcome["ok"])

    def test_numeric_claimed_amounts_accepted(self):
        outcome = verify(self._receipt(total=11.46, subtotal=9.25))
        self.assertTrue(outcome["ok"])

    def test_nothing_claimed_still_computes(self):
        outcome = verify({"items": COFFEE_SHOP})
        self.assertTrue(outcome["ok"])
        self.assertEqual(outcome["checked"], [])
        self.assertEqual(outcome["computed"]["total"], "9.25")

    def test_change_claim_without_paid_is_an_error(self):
        with self.assertRaises(ReceiptError):
            verify({"items": COFFEE_SHOP, "change": "1.00"})

    def test_missing_items_is_an_error(self):
        with self.assertRaises(ReceiptError):
            verify({"total": "1.00"})


class TestMakeChange(unittest.TestCase):
    def test_usd_breakdown(self):
        r = make_change("17.83", 20)
        self.assertEqual(r["change"], "2.17")
        self.assertEqual(
            r["breakdown"],
            [
                {"denomination": "1.00", "count": 2},
                {"denomination": "0.10", "count": 1},
                {"denomination": "0.05", "count": 1},
                {"denomination": "0.01", "count": 2},
            ],
        )
        self.assertEqual(r["remainder"], "0.00")

    def test_exact_payment(self):
        r = make_change("9.25", "9.25")
        self.assertEqual(r["change"], "0.00")
        self.assertEqual(r["breakdown"], [])

    def test_custom_denominations_with_remainder(self):
        # EUR-style without 1/2-cent coins: 0.03 cannot be paid exactly.
        r = make_change("9.97", 10, denominations=[1, "0.50", "0.20", "0.10", "0.05"])
        self.assertEqual(r["change"], "0.03")
        self.assertEqual(r["breakdown"], [])
        self.assertEqual(r["remainder"], "0.03")

    def test_underpayment_raises(self):
        with self.assertRaises(ReceiptError):
            make_change(20, "17.83")


if __name__ == "__main__":
    unittest.main()
