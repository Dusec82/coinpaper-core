"""Overlapping subscribers must share one request per cache and pair."""
from concurrent.futures import ThreadPoolExecutor
import fcntl
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest
from unittest.mock import patch

from scripts import quotes


class ConcurrentTests(unittest.TestCase):
    def exercise(self, fail, skew=False):
        blocked, fetching = Event(), Event()
        flock = fcntl.flock
        now = int(time.time())
        rows = [[now//300*300-i*300, 1, 5, 2, 4, 8] for i in range(288)]

        def observe(fd, operation):
            try:
                return flock(fd, operation)
            except BlockingIOError:
                blocked.set()
                raise

        def request(exchange, symbol, timestamp, period, cached, offsets):
            if symbol == "BTC":
                fetching.set()
                self.assertTrue(blocked.wait(5))
                if skew:
                    offsets.append(600)
                    raise ValueError("no usable snapshot")
                if fail:
                    raise TimeoutError
            return rows

        with TemporaryDirectory() as directory, patch.object(quotes, "candles", side_effect=request) as fetch, \
                patch.object(fcntl, "flock", side_effect=observe), ThreadPoolExecutor(2) as pool:
            if fail:
                target = quotes.cache_path(directory, "BTC", "24H")
                quotes.publish(target, dict(quotes.snapshot(rows, now), symbol="BTC"))
                original = target.read_bytes()
            first = pool.submit(quotes.refresh, directory)
            self.assertTrue(fetching.wait(5))
            self.assertEqual(quotes.refresh(directory, "ETH")["symbol"], "ETH")
            second = pool.submit(quotes.refresh, directory)
            if fail:
                with self.assertRaises(ValueError) as leader:
                    first.result(timeout=5)
                self.assertEqual(isinstance(leader.exception, quotes.ClockSkewError), skew)
                with self.assertRaisesRegex(ValueError, "concurrent refresh failed"):
                    second.result(timeout=5)
                self.assertEqual(target.read_bytes(), original)
                self.assertEqual(fetch.call_count, 1 + len(quotes.EXCHANGES))
            else:
                self.assertEqual(first.result(timeout=5), second.result(timeout=5))
                self.assertEqual(fetch.call_count, 2)

    def test_share_success(self):
        self.exercise(False)

    def test_share_failure_with_old_cache(self):
        self.exercise(True)

    def test_clock_hint_only_for_leader(self):
        self.exercise(True, skew=True)
