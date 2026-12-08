import unittest

from warehouse.pricing import apply_discount


class WarehousePricingTests(unittest.TestCase):
    def test_zero_percent_returns_amount(self):
        self.assertEqual(apply_discount(1000, 0), 1000)

    def test_full_percent_returns_zero(self):
        self.assertEqual(apply_discount(1000, 100), 0)

    def test_negative_percent_is_rejected(self):
        with self.assertRaises(ValueError):
            apply_discount(1000, -1)

    def test_above_100_is_rejected(self):
        with self.assertRaises(ValueError):
            apply_discount(1000, 101)

    def test_non_int_is_rejected(self):
        with self.assertRaises(TypeError):
            apply_discount(1000, 10.0)
        with self.assertRaises(TypeError):
            apply_discount(1000, True)

    def test_typical_discount(self):
        self.assertEqual(apply_discount(1000, 10), 900)

    def test_rounding_down(self):
        self.assertEqual(apply_discount(199, 33), 134)

    def test_negative_amount_is_rejected(self):
        with self.assertRaises(ValueError):
            apply_discount(-1, 10)


if __name__ == "__main__":
    unittest.main()
