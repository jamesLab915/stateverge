"""Bounded reconnect policy. Recovery itself must not recreate HTTP 429."""
from __future__ import annotations

import random
import time


class RetryBudgetExceeded(RuntimeError):
    pass


class RateLimited(RuntimeError):
    def __init__(self, retry_after=None):
        super().__init__('rate limited')
        self.retry_after = retry_after


def parse_retry_after(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        seconds = float(text)
    except ValueError:
        return None
    if seconds < 0:
        return None
    return seconds


def backoff_delay(attempt, *, base=1.0, cap=60.0, jitter=0.25, retry_after=None, rng=None):
    """Exponential delay with cap and jitter. Retry-After wins when larger."""
    if attempt < 0:
        raise ValueError('attempt')
    rng = rng or random.random
    raw = min(cap, base * (2 ** attempt))
    spread = raw * jitter
    delay = raw - spread + (2 * spread * rng())
    delay = max(0.0, min(cap, delay))
    hinted = parse_retry_after(retry_after)
    if hinted is not None:
        delay = min(cap, max(delay, hinted))
    return delay


class ReconnectPolicy:
    def __init__(self, *, max_attempts=5, base=1.0, cap=60.0, jitter=0.25,
                 window_seconds=2700, sleeper=time.sleep, clock=time.monotonic, rng=None):
        if max_attempts < 1 or base <= 0 or cap < base or not 0 <= jitter <= 1:
            raise ValueError('policy')
        self.max_attempts = max_attempts
        self.base = base
        self.cap = cap
        self.jitter = jitter
        self.window_seconds = window_seconds
        self.sleeper = sleeper
        self.clock = clock
        self.rng = rng
        self.attempts = 0
        self.started = clock()

    def remaining_budget(self):
        return max(0, self.max_attempts - self.attempts)

    def expired(self):
        return (self.clock() - self.started) >= self.window_seconds

    def next_delay(self, retry_after=None):
        if self.attempts >= self.max_attempts or self.expired():
            raise RetryBudgetExceeded('reconnect budget exhausted')
        delay = backoff_delay(self.attempts, base=self.base, cap=self.cap,
                              jitter=self.jitter, retry_after=retry_after, rng=self.rng)
        self.attempts += 1
        return delay

    def wait(self, stop=None, retry_after=None):
        delay = self.next_delay(retry_after)
        if stop is None:
            self.sleeper(delay)
            return delay
        if stop.wait(delay):
            return None
        return delay
