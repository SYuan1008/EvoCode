import unittest

from billing.invoice import LineItem, refund, subtotal, total


class InvoiceTests(unittest.TestCase):
    def test_subtotal(self):
        self.assertEqual(subtotal([LineItem("a", 2, 1000), LineItem("b", 1, 500)]), 2500)

    def test_no_discount_or_tax(self):
        self.assertEqual(total([LineItem("a", 2, 5000)]), 10000)

    def test_discount_before_tax(self):
        self.assertEqual(total([LineItem("a", 1, 10000)], discount_bps=1000, tax_bps=825), 9743)

    def test_full_discount(self):
        self.assertEqual(total([LineItem("a", 1, 10000)], discount_bps=10000, tax_bps=825), 0)

    def test_refund_is_proportional(self):
        lines = [LineItem("a", 2, 10000)]
        self.assertEqual(refund(lines, {"a": 1}, discount_bps=1000, tax_bps=825), 9743)

    def test_full_refund_equals_total(self):
        lines = [LineItem("a", 2, 10000)]
        self.assertEqual(refund(lines, {"a": 2}, discount_bps=1000, tax_bps=825),
                         total(lines, discount_bps=1000, tax_bps=825))

    def test_negative_quantity_is_rejected(self):
        with self.assertRaises(ValueError):
            subtotal([LineItem("a", -1, 100)])

    def test_bad_basis_points_are_rejected(self):
        with self.assertRaises(ValueError):
            total([LineItem("a", 1, 100)], discount_bps=10001)
        with self.assertRaises(ValueError):
            total([LineItem("a", 1, 100)], tax_bps=-1)

    def test_bool_quantity_is_rejected(self):
        with self.assertRaises(TypeError):
            subtotal([LineItem("a", True, 100)])

    def test_mixed_lines(self):
        lines = [LineItem("a", 2, 1000), LineItem("b", 3, 500)]
        self.assertEqual(total(lines, discount_bps=500, tax_bps=1000), 3658)


if __name__ == "__main__":
    unittest.main()
