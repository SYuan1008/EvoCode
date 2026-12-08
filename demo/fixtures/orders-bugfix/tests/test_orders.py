import unittest

from orders.state import total_cents, transition


class OrderStateTests(unittest.TestCase):
    def test_pending_pay_paid(self):
        self.assertEqual(transition("pending", "pay"), "paid")

    def test_paid_ship_shipped(self):
        self.assertEqual(transition("paid", "ship"), "shipped")

    def test_cancelled_cannot_pay(self):
        with self.assertRaises(ValueError):
            transition("cancelled", "pay")

    def test_shipped_cannot_pay(self):
        with self.assertRaises(ValueError):
            transition("shipped", "pay")

    def test_pending_cannot_ship(self):
        with self.assertRaises(ValueError):
            transition("pending", "ship")

    def test_shipped_cannot_cancel(self):
        with self.assertRaises(ValueError):
            transition("shipped", "cancel")


class OrderTotalTests(unittest.TestCase):
    def test_zero_tax(self):
        self.assertEqual(total_cents(200, 0), 200)

    def test_round_half_up(self):
        self.assertEqual(total_cents(200, 25), 201)

    def test_typical_tax(self):
        self.assertEqual(total_cents(199, 825), 215)

    def test_negative_subtotal_is_rejected(self):
        with self.assertRaises(ValueError):
            total_cents(-1, 0)

    def test_bool_tax_is_rejected(self):
        with self.assertRaises(TypeError):
            total_cents(200, True)


if __name__ == "__main__":
    unittest.main()
