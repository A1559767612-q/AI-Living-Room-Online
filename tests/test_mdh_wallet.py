from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from unittest import TestCase
from lobby.mdh.wallet import Wallet


class WalletTests(TestCase):
    def test_replay_and_release(self):
        w=Wallet('8.3')
        for _ in range(2):
            w.hold('a','3.2')
        self.assertEqual(w.available,Decimal('5.1'))
        with self.assertRaises(ValueError):
            w.hold('a',3)
        w.release('a')
        w.release('a')
        with self.assertRaises(ValueError):
            w.capture('a')
        self.assertEqual(w.available,w.balance)
        for bad in ('NaN','Infinity','1e-999',True,0,-1,1.1):
            with self.assertRaises(ValueError):
                w.hold('b',bad)

    def test_concurrent(self):
        w=Wallet(100)
        def buy(i):
            try:
                w.hold(str(i),30)
                w.capture(str(i))
                w.capture(str(i))
                return 1
            except ValueError:
                return 0
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(buy,range(20))),3)
        self.assertEqual((w.balance,w.available),(10,10))
