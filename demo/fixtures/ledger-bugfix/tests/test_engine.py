import unittest

from ledger.engine import Entry, Ledger


class LedgerTests(unittest.TestCase):
    def test_posts_accumulate(self):
        ledger = Ledger()
        ledger.post(Entry("cash", 100))
        ledger.post(Entry("cash", 200))
        self.assertEqual(ledger.balance("cash"), 300)

    def test_duplicate_key_same_account_is_ignored(self):
        ledger = Ledger()
        ledger.post(Entry("cash", 100, idempotency_key="k"))
        ledger.post(Entry("cash", 50, idempotency_key="k"))
        self.assertEqual(ledger.balance("cash"), 100)
        self.assertEqual(len(ledger.applied_entries()), 1)

    def test_duplicate_key_across_accounts_is_ignored(self):
        ledger = Ledger()
        ledger.post(Entry("cash", 100, idempotency_key="k"))
        ledger.post(Entry("bank", 50, idempotency_key="k"))
        self.assertEqual(ledger.balance("cash"), 100)
        self.assertEqual(ledger.balance("bank"), 0)

    def test_transfer_fee_credits_net_amount(self):
        ledger = Ledger()
        ledger.transfer("cash", "bank", 1000, fee_bps=100)
        self.assertEqual(ledger.balance("cash"), -1000)
        self.assertEqual(ledger.balance("bank"), 990)
        self.assertEqual(ledger.balance("fees"), 10)

    def test_transfer_retry_is_idempotent(self):
        ledger = Ledger()
        ledger.transfer("cash", "bank", 1000, fee_bps=100, idempotency_key="t1")
        ledger.transfer("cash", "bank", 1000, fee_bps=100, idempotency_key="t1")
        self.assertEqual(ledger.balance("cash"), -1000)
        self.assertEqual(ledger.balance("bank"), 990)
        self.assertEqual(len(ledger.applied_entries()), 3)

    def test_invalid_amount_is_rejected(self):
        ledger = Ledger()
        with self.assertRaises(ValueError):
            ledger.transfer("a", "b", 0)
        with self.assertRaises(ValueError):
            ledger.transfer("a", "b", -1)

    def test_invalid_fee_bps_is_rejected(self):
        ledger = Ledger()
        with self.assertRaises(ValueError):
            ledger.transfer("a", "b", 100, fee_bps=-1)
        with self.assertRaises(ValueError):
            ledger.transfer("a", "b", 100, fee_bps=10001)

    def test_missing_balance_is_zero(self):
        self.assertEqual(Ledger().balance("missing"), 0)

    def test_bool_and_float_amounts_are_rejected(self):
        ledger = Ledger()
        with self.assertRaises(TypeError):
            ledger.post(Entry("cash", True))
        with self.assertRaises(TypeError):
            ledger.post(Entry("cash", 1.5))

    def test_non_usd_is_rejected(self):
        with self.assertRaises(ValueError):
            Ledger().post(Entry("cash", 100, currency="EUR"))


if __name__ == "__main__":
    unittest.main()
