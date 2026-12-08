import unittest

from inventory.stock import available


class InventoryStockTests(unittest.TestCase):
    def test_zero_reserved_returns_stock(self):
        self.assertEqual(available(10, 0), 10)

    def test_typical_reservation(self):
        self.assertEqual(available(10, 3), 7)

    def test_negative_stock_is_rejected(self):
        with self.assertRaises(ValueError):
            available(-1, 0)

    def test_negative_reserved_is_rejected(self):
        with self.assertRaises(ValueError):
            available(10, -1)

    def test_bool_stock_is_rejected(self):
        with self.assertRaises(TypeError):
            available(True, 0)

    def test_bool_reserved_is_rejected(self):
        with self.assertRaises(TypeError):
            available(10, True)

    def test_float_reserved_is_rejected(self):
        with self.assertRaises(TypeError):
            available(10, 1.5)


if __name__ == "__main__":
    unittest.main()
