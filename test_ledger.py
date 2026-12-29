import unittest
from collections import defaultdict

from ledger import Ledger


class Accounting(unittest.TestCase):
    def setUp(self):
        self.book = Ledger()
        self.book.transfer(24000)
        self.book.record("FICTION", 8, 1250, 20)

    def test_cash_flows_do_not_create_profit(self):
        for flow in (7300, -3500, -11000):
            self.book.transfer(flow)
            self.assertEqual(self.book.snapshot({"FICTION": 1300})["pnl"], 380)

    def test_partial_sale(self):
        self.book.record("FICTION", -3, 1320, 10)
        self.assertEqual(self.book.snapshot({"FICTION": 1300}),
                         dict(cash=17930, market=6500, equity=24430,
                              net_flows=24000, pnl=430))

    def test_close_at_loss(self):
        self.book.record("FICTION", -8, 1200, 15)
        self.assertEqual(self.book.snapshot({})["pnl"], -435)

    def test_isolated_books(self):
        other = Ledger()
        self.assertEqual(other.positions, {})
        self.assertEqual(other.snapshot({})["equity"], 0)

    def test_no_silent_mark(self):
        with self.assertRaises(KeyError):
            self.book.snapshot({})

    def test_rejected_events_are_atomic(self):
        before = self.book.snapshot({"FICTION": 1200})
        for args in [(-9, 1), (50, 900), (1, 2, -1), (0, 1), (1, 1.5)]:
            with self.assertRaises(ValueError):
                self.book.record("FICTION", *args)
        with self.assertRaises(ValueError):
            self.book.transfer(-24000)
        self.assertEqual(before, self.book.snapshot({"FICTION": 1200}))

    def test_missing_mark_does_not_use_mapping_default(self):
        marks = defaultdict(int)
        with self.assertRaises(KeyError):
            self.book.snapshot(marks)
        self.assertEqual(marks, {})
        self.assertEqual(self.book.snapshot({"FICTION": 0})["market"], 0)

    def test_padded_symbols_cannot_split_a_position(self):
        before = self.book.snapshot({"FICTION": 1300})
        for symbol in (" FICTION", "FICTION ", "FICTION\u3000"):
            with self.subTest(symbol=symbol), self.assertRaisesRegex(ValueError, "symbol"):
                self.book.record(symbol, 1, 500)
        self.assertEqual(self.book.positions, {"FICTION": 8})
        self.assertEqual(self.book.snapshot({"FICTION": 1300}), before)

    def test_two_positions(self):
        self.book.record("MOCK", 3, 500)
        result = self.book.snapshot({"FICTION": 1250, "MOCK": 510})
        self.assertEqual(result["pnl"], 10)
