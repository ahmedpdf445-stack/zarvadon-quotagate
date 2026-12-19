import unittest
from datetime import datetime, timedelta

from quotagate.ledger import Call, Ledger
from quotagate.weights import QUOTA_WEIGHTS, Usage, load_prices, price_of, usd


class WeightTests(unittest.TestCase):
    def test_quota_units(self):
        u = Usage(input=1, output=1)
        self.assertAlmostEqual(u.quota_units(), QUOTA_WEIGHTS["input"] + QUOTA_WEIGHTS["output"])

    def test_cache_read_is_cheaper_than_input(self):
        self.assertLess(QUOTA_WEIGHTS["cache_read"], QUOTA_WEIGHTS["input"])

    def test_total_tokens(self):
        self.assertEqual(Usage(input=1, cache_write=2, cache_read=3, output=4).total_tokens(), 10)

    def test_usd_uses_per_million_rates(self):
        prices = load_prices()
        price = price_of(prices, "claude-sonnet-5.5")
        self.assertAlmostEqual(usd(Usage(input=1_000_000), price), price.input)

    def test_unknown_model_raises(self):
        with self.assertRaises(KeyError):
            price_of(load_prices(), "claude-nope")

    def test_prices_carry_their_source(self):
        prices = load_prices()
        self.assertIn("platform.claude.com", prices["source"])
        self.assertEqual(prices["checked"], "2026-12-19")


class LedgerTests(unittest.TestCase):
    def test_totals_by_task_order(self):
        ledger = Ledger()
        base = datetime(2026, 12, 18, 9, 0)
        ledger.record(Call(base, "small", "m", Usage(input=10)))
        ledger.record(Call(base, "big", "m", Usage(input=1000)))
        totals = ledger.totals_by_task()
        self.assertEqual(totals[0].task_id, "big")
        self.assertEqual(totals[0].usage.input, 1000)

    def test_usage_between_is_half_open(self):
        ledger = Ledger()
        t = datetime(2026, 12, 18, 9, 0)
        ledger.record(Call(t, "a", "m", Usage(input=5)))
        self.assertEqual(ledger.usage_between(t, t + timedelta(minutes=1)).input, 5)
        self.assertEqual(ledger.usage_between(t, t).input, 0)

    def test_escalations_counted(self):
        ledger = Ledger()
        t = datetime(2026, 12, 18, 9, 0)
        ledger.record(Call(t, "a", "m", Usage(input=1), gate="escalated"))
        ledger.record(Call(t, "a", "m", Usage(input=1), gate="accepted"))
        self.assertEqual(ledger.escalations(), 1)


if __name__ == "__main__":
    unittest.main()
