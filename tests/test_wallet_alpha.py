import unittest
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

from lobby.mdh.wallet import Wallet


class WalletTests(unittest.TestCase):
    def setUp(self):
        self.wallet = Wallet(100)

    def test_balance_and_available_are_decimal(self):
        self.assertIsInstance(self.wallet.balance, Decimal)
        self.assertIsInstance(self.wallet.available, Decimal)
        self.assertEqual(self.wallet.balance, Decimal("100"))
        self.assertEqual(self.wallet.available, Decimal("100"))

    def test_concurrent_auction_and_flash_sale_only_one_succeeds(self):
        barrier = Barrier(2)
        operations = (("auction-70", 70), ("flash-sale-40", 40))

        def attempt_hold(operation):
            op_id, amount = operation
            barrier.wait()
            try:
                self.wallet.hold(op_id, amount)
            except ValueError as exc:
                return op_id, exc
            return op_id, None

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(attempt_hold, operations))

        successes = [op_id for op_id, error in results if error is None]
        failures = [error for _, error in results if error is not None]

        self.assertEqual(len(successes), 1)
        self.assertEqual(len(failures), 1)
        self.assertIsInstance(failures[0], ValueError)

        held_amount = (
            Decimal("70") if successes[0] == "auction-70" else Decimal("40")
        )
        self.assertEqual(self.wallet.balance, Decimal("100"))
        self.assertEqual(self.wallet.available, Decimal("100") - held_amount)

    def test_repeated_capture_is_idempotent(self):
        self.wallet.hold("auction-70", 70)
        self.wallet.capture("auction-70")

        self.assertEqual(self.wallet.balance, Decimal("30"))
        self.assertEqual(self.wallet.available, Decimal("30"))

        self.wallet.capture("auction-70")

        self.assertEqual(self.wallet.balance, Decimal("30"))
        self.assertEqual(self.wallet.available, Decimal("30"))

    def test_released_hold_cannot_be_captured(self):
        self.wallet.hold("auction-70", 70)
        self.wallet.release("auction-70")

        self.assertEqual(self.wallet.balance, Decimal("100"))
        self.assertEqual(self.wallet.available, Decimal("100"))

        with self.assertRaises(ValueError):
            self.wallet.capture("auction-70")


if __name__ == "__main__":
    unittest.main()
