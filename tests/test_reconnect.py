import unittest
from stateverge_super_agent.core.reconnect import (
    ReconnectPolicy, RetryBudgetExceeded, backoff_delay, parse_retry_after)


class Reconnect(unittest.TestCase):
    def test_retry_after_and_cap(self):
        self.assertEqual(parse_retry_after('7'), 7.0)
        self.assertIsNone(parse_retry_after('nope'))
        delay = backoff_delay(8, base=2, cap=10, jitter=0, rng=lambda: 0.5)
        self.assertEqual(delay, 10)
        honored = backoff_delay(0, base=1, cap=30, jitter=0, retry_after=12, rng=lambda: 0)
        self.assertEqual(honored, 12)

    def test_jitter_bounds(self):
        low = backoff_delay(2, base=2, cap=60, jitter=0.25, rng=lambda: 0)
        high = backoff_delay(2, base=2, cap=60, jitter=0.25, rng=lambda: 1)
        self.assertGreaterEqual(low, 6)
        self.assertLessEqual(high, 10)
        self.assertNotEqual(low, high)

    def test_budget(self):
        sleeps = []
        policy = ReconnectPolicy(max_attempts=3, base=1, cap=8, jitter=0,
                                 sleeper=sleeps.append, rng=lambda: 0.5)
        self.assertEqual(policy.wait(), 1)
        self.assertEqual(policy.wait(), 2)
        self.assertEqual(policy.wait(), 4)
        with self.assertRaises(RetryBudgetExceeded):
            policy.wait()
        self.assertEqual(sleeps, [1, 2, 4])
        self.assertEqual(policy.remaining_budget(), 0)
