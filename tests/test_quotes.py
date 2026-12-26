from email.utils import formatdate
import io
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

from scripts import quotes


class FeedTest(unittest.TestCase):
    def setUp(self):
        self.start = 1_800_000_000
        self.now = self.start + 287*300 + 57
        self.rows = [[self.start+300*i, 1, 5, 2, 4, 8] for i in range(288)]
        self.payload = json.dumps(self.rows).encode()

    def response(self, delta, payload=b"{}", age="0"):
        stream = io.BytesIO(payload)
        stream.headers = {"Date": formatdate(self.now + delta, usegmt=True), "Age": age}
        return stream

    def test_clock_evidence(self):
        with TemporaryDirectory() as tmp, patch.object(quotes.time, "time", return_value=self.now), \
                patch.object(quotes.urllib.request, "urlopen") as fetch:
            target = Path(tmp)/"btc.json"
            fetch.return_value = self.response(0, self.payload)
            quotes.refresh(tmp)
            saved = target.read_bytes()
            for a, b, c, skew in [
                (300, 360, None, True), (-3600, -3598, -3601, True),
                (299, 299, None, False), (300, 361, None, False),
                (600, 600, 0, False), (600, None, None, False),
                (None, None, None, False),
            ]:
                with self.subTest(offsets=(a, b, c)):
                    fetch.reset_mock()
                    fetch.side_effect = [TimeoutError() if d is None else self.response(d)
                                         for d in (a, b, c)]
                    with self.assertRaises(ValueError) as error:
                        quotes.refresh(tmp)
                    self.assertEqual(isinstance(error.exception, quotes.ClockSkewError), skew)
                    self.assertEqual(fetch.call_count, 3)
                    self.assertEqual(target.read_bytes(), saved)
            fetch.side_effect = [self.response(-600, age="600"), self.response(-600), TimeoutError()]
            with self.assertRaisesRegex(ValueError, "all exchanges unavailable"):
                quotes.refresh(tmp)
            # An available venue wins even if the two failed sources disagree with local time.
            valid = {"data": {"pair": "BTC/USD", "ohlc": [
                dict(timestamp=str(t), low="1", high="5", open="2", close="4", volume="8")
                for t, *_ in self.rows]}}
            fetch.side_effect = [self.response(600), self.response(600),
                                 self.response(600, json.dumps(valid).encode())]
            with patch.object(quotes.time, "time", return_value=self.now + 1):
                self.assertEqual(quotes.refresh(tmp)["exchange"], "Bitstamp")

    def test_clock_recovery(self):
        with TemporaryDirectory() as tmp, patch.object(quotes.time, "time", return_value=self.now) as clock, \
                patch.object(quotes.urllib.request, "urlopen") as fetch:
            # The computer is one hour ahead of the exchange.
            clock.return_value = self.now + 3600
            fetch.side_effect = [self.response(0, self.payload), self.response(0),
                                 TimeoutError(), self.response(0, self.payload)]
            with self.assertRaises(quotes.ClockSkewError):
                quotes.refresh(tmp)
            clock.return_value = self.now
            result = quotes.refresh(tmp)
            self.assertEqual(result["end"], self.now)
            self.assertEqual(quotes.read_cache(Path(tmp)/"btc.json", "BTC"), result)

    def test_clock_sample_limits(self):
        with TemporaryDirectory() as tmp, patch.object(quotes.time, "time", return_value=self.now), \
                patch.object(quotes.urllib.request, "urlopen") as fetch:
            # Age can move a sample across the five-minute threshold.
            fetch.side_effect = [self.response(290, age="10"), self.response(300), TimeoutError()]
            with self.assertRaises(quotes.ClockSkewError):
                quotes.refresh(tmp)
            self.assertEqual(quotes.clock_offset({"Date": formatdate(self.now - 600, usegmt=True)}), -600)
            # An HTTP error with a Date header does not corroborate a lone sample.
            headers = {"Date": formatdate(self.now + 600, usegmt=True)}
            error = HTTPError("https://example.org", 503, "busy", headers, io.BytesIO())
            self.addCleanup(error.close)
            fetch.side_effect = [self.response(600), error, TimeoutError()]
            with self.assertRaisesRegex(ValueError, "all exchanges unavailable"):
                quotes.refresh(tmp)

    def test_clock_cli(self):
        with TemporaryDirectory() as tmp, patch.object(quotes.time, "time", return_value=self.now), \
                patch.object(quotes.urllib.request, "urlopen") as fetch, \
                patch("sys.argv", ["quotes.py", "--cache-dir", tmp, "BTC", "24H"]), \
                patch("sys.stdout", new_callable=io.StringIO) as out, \
                patch("sys.stderr", new_callable=io.StringIO) as err:
            fetch.side_effect = [self.response(-3600), TimeoutError(), self.response(-3600)]
            with self.assertRaises(SystemExit) as result:
                runpy.run_path(quotes.__file__, run_name="__main__")
            self.assertEqual(result.exception.code, 3)
            self.assertIn("Check the system date and time", err.getvalue())
            self.assertEqual(out.getvalue(), "")
            self.assertFalse((Path(tmp)/"btc.json").exists())

    def test_optional_clock_headers(self):
        date = formatdate(self.now, usegmt=True)
        for headers in [{}, {"Date": "broken"}, {"Date": date, "Age": "-1"},
                        {"Date": date + " extra"}, {"Date": date, "Age": "x"}]:
            self.assertIsNone(quotes.clock_offset(headers))

    def test_partial(self):
        data = quotes.snapshot(self.rows[::-1], self.now)
        self.assertEqual(data["bars"], self.rows)
        self.assertEqual(data["end"], self.now)
        completed = quotes.snapshot(self.rows, self.now+300)
        self.assertEqual(completed["end"], self.start+86400)

    def test_rejects_bad_data(self):
        for index, value in [(0, self.start+300), (0, self.start+10),
                             (1, -3), (2, 0), (3, None), (4, 8),
                             (4, float("inf")), (5, -1), (5, False)]:
            row = self.rows[0][:]
            row[index] = value
            with self.assertRaises(ValueError):
                quotes.snapshot([row]+self.rows[1:], self.now)
        for data in [[], self.rows[:-1], self.rows*2, "wrong"]:
            with self.assertRaises(ValueError):
                quotes.snapshot(data, self.now)
        with self.assertRaises(ValueError):
            quotes.snapshot(self.rows, self.now+1000)

    @patch("scripts.quotes.urllib.request.urlopen")
    def test_atomic_cache_and_offline(self, fetch):
        with TemporaryDirectory() as tmp, \
                patch("scripts.quotes.time.time",return_value=self.now), \
                patch("sys.stdout",new_callable=io.StringIO) as stdout:
            fetch.return_value=io.BytesIO(self.payload)
            quotes.main(tmp)
            data=(Path(tmp)/"btc.json").read_text()
            self.assertEqual(json.loads(data),json.loads(stdout.getvalue()))
            self.assertEqual((Path(tmp)/"btc.json").stat().st_mode & 0o777, 0o600)
            for raw in [b"{}", b"[]"*150000, b"{"]:
                fetch.return_value=io.BytesIO(raw)
                with self.assertRaises(ValueError):
                    quotes.main(tmp)
                self.assertEqual((Path(tmp)/"btc.json").read_text(), data)

    @patch("scripts.quotes.urllib.request.urlopen")
    def test_isolated_pairs(self, fetch):
        with TemporaryDirectory() as tmp, \
                patch("scripts.quotes.time.time",return_value=self.now), \
                patch("sys.stdout",new_callable=io.StringIO):
            for bad in ["", "btc", "../BTC", "DOGE", "ETH-USD"]:
                with self.assertRaises(ValueError):
                    quotes.main(tmp, bad)
            fetch.assert_not_called()
            for symbol in ["BTC", "ETH", "SOL"]:
                fetch.return_value = io.BytesIO(self.payload)
                quotes.main(tmp, symbol)
                req = fetch.call_args.args[0]
                self.assertIn(f"/products/{symbol}-USD/candles?", req.full_url)
            self.assertEqual(fetch.call_count,3)
            for symbol in ["BTC", "ETH", "SOL"]:
                path = Path(tmp) / (symbol.lower()+".json")
                self.assertEqual(json.loads(path.read_text())["symbol"],symbol)

    @patch("scripts.quotes.urllib.request.urlopen")
    def test_delayed_response_keeps_newer_snapshot(self, fetch):
        previous = [[self.start-300, 1, 5, 2, 4, 8]] + self.rows[:-1]
        with TemporaryDirectory() as tmp, \
                patch("scripts.quotes.time.time", side_effect=[self.now, self.now+60, self.now+60]), \
                patch("sys.stdout", new_callable=io.StringIO) as stdout:
            fetch.side_effect = [io.BytesIO(self.payload), io.BytesIO(json.dumps(previous).encode())]
            quotes.main(tmp, "ETH")
            target = Path(tmp) / "eth.json"
            original = target.read_bytes()
            quotes.main(tmp, "ETH")
            self.assertEqual(target.read_bytes(), original)
            first, second = stdout.getvalue().splitlines()
            self.assertEqual(json.loads(second), json.loads(first))
            self.assertEqual(json.loads(second)["end"], self.now)

    def test_invalid_cache_cannot_block_recovery(self):
        with TemporaryDirectory() as tmp, \
                patch("scripts.quotes.time.time", return_value=self.now):
            target = Path(tmp) / "btc.json"
            valid = quotes.snapshot(self.rows, self.now)
            fresh = dict(valid, symbol="BTC")
            for bad in [None, dict(valid, symbol="ETH"), dict(valid, end=self.now+100),
                        dict(valid, bars=self.rows[::-1]), dict(valid, bars=[])]:
                target.write_text(json.dumps(bad))
                quotes.publish(target, fresh)
                self.assertEqual(json.loads(target.read_text()), fresh)
            target.write_text(json.dumps(valid))
            self.assertEqual(quotes.publish(target, dict(fresh, end=self.now-1)), valid)

    def test_volume_timeout_counts_only_the_trailing_silence(self):
        for period in quotes.WINDOWS:
            for exchange in quotes.EXCHANGES:
                with self.subTest(period=period, exchange=exchange):
                    step, count = quotes.window(period, exchange)
                    start = self.start // step * step
                    rows = [[start + i*step, 4, 4, 4, 4, 0] for i in range(count)]
                    silent = (300 + step - 1) // step
                    rows[-silent-1][5] = 0.00001
                    cutoff = rows[-silent][0] + 300
                    quotes.snapshot(rows, cutoff-1, period, exchange)
                    with self.assertRaisesRegex(ValueError, "trading volume"):
                        quotes.snapshot(rows[::-1], cutoff, period, exchange)
                    # A trade at the same price is still activity.
                    rows[-1][5] = 0.00001
                    quotes.snapshot(rows, cutoff, period, exchange)

    def test_volume_failover_and_recovery(self):
        # Model the Coinbase interruption on 19 December 2026.
        halted = [r[:] for r in self.rows]
        for r in halted[-26:]:
            r[1:] = [47159.99] * 4 + [0]
        recovered = [r[:] for r in halted]
        recovered[-1][1:] = [46718.34] * 4 + [0.1]
        active = [[r[0], 46700, 46700, 46700, 46700, 2] for r in self.rows]
        with TemporaryDirectory() as tmp, patch.object(quotes.time, "time") as clock, \
                patch.object(quotes, "candles") as fetch:
            clock.return_value = halted[-1][0] + 60
            target = Path(tmp) / "btc.json"
            fetch.side_effect = [halted, active]
            result = quotes.refresh(tmp)
            self.assertEqual(result["exchange"], "Kraken")
            self.assertEqual(result["bars"], active)
            self.assertEqual([c.args[0] for c in fetch.call_args_list], ["Coinbase", "Kraken"])
            saved = target.read_bytes()
            clock.return_value += 60
            fetch.side_effect = [halted, halted, TimeoutError()]
            with self.assertRaisesRegex(ValueError, "all exchanges unavailable"):
                quotes.refresh(tmp)
            self.assertEqual(target.read_bytes(), saved)
            clock.return_value += 60
            fetch.side_effect = [halted, halted, active]
            self.assertEqual(quotes.refresh(tmp)["exchange"], "Bitstamp")
            clock.return_value += 30
            fetch.side_effect = [recovered]
            result = quotes.refresh(tmp)
            self.assertEqual(result["exchange"], "Coinbase")
            self.assertEqual(result["bars"], recovered)
            self.assertEqual(json.loads(target.read_text()), result)

    def test_failover_and_recovery(self):
        kraken = {"error": [], "result": {"XXBTZUSD": [
            [t, "2", "5", "1", "3", "2.5", "9", 10] for t, *_ in self.rows]}}
        bitstamp = {"data": {"pair": "BTC/USD", "ohlc": [
            dict(timestamp=str(t), low="1", high="5", open="2", close="4.5", volume="6")
            for t, *_ in self.rows]}}
        with TemporaryDirectory() as tmp, \
                patch("scripts.quotes.time.time") as clock, \
                patch("scripts.quotes.request_json") as fetch, \
                patch("sys.stdout", new_callable=io.StringIO) as out:
            target = Path(tmp) / "btc.json"
            for tick, (responses, name, close, volume) in enumerate([
                ([TimeoutError(), kraken], "Kraken", 3, 9),
                ([self.rows[:-1], {"error": ["busy"]}, bitstamp], "Bitstamp", 4.5, 6),
                ([self.rows], "Coinbase", 4, 8),
            ]):
                clock.return_value = self.now + tick * 60
                fetch.reset_mock()
                fetch.side_effect = responses
                quotes.main(tmp)
                self.assertEqual(fetch.call_count, len(responses))
                data = json.loads(target.read_text())
                self.assertEqual(data, json.loads(out.getvalue().splitlines()[-1]))
                self.assertEqual(data["exchange"], name)
                self.assertEqual(data["bars"], [[r[0], 1, 5, 2, close, volume] for r in self.rows])
            original = target.read_bytes()
            fetch.side_effect = [OSError(), kraken["result"], {"data": {"pair": "ETH/USD"}}]
            with self.assertRaises(ValueError):
                quotes.main(tmp)
            self.assertEqual(target.read_bytes(), original)

    def test_windows_and_independent_caches(self):
        with TemporaryDirectory() as tmp, \
                patch("scripts.quotes.time.time", return_value=self.now), \
                patch("scripts.quotes.request_json") as fetch, \
                patch("sys.stdout", new_callable=io.StringIO):
            for period, (step, count) in quotes.WINDOWS.items():
                last = self.now // step * step
                rows = [[last-i*step, 1, 5, 2, 4, 8] for i in range(count)]
                fetch.return_value = rows
                quotes.main(tmp, "BTC", period)
                self.assertIn(f"granularity={step}&", fetch.call_args.args[0])
                suffix = "" if period == "24H" else "-" + period.lower()
                path = Path(tmp) / f"btc{suffix}.json"
                self.assertEqual(quotes.read_cache(path, "BTC", period)["bars"], rows[::-1])
                self.assertIsNone(quotes.read_cache(path, "BTC", "bad"))
                with self.assertRaises(ValueError):
                    quotes.snapshot(rows[:-1], self.now, period)
            self.assertEqual(len(list(Path(tmp).glob("*.json"))), 4)
            with self.assertRaises(ValueError):
                quotes.main(tmp, "BTC", "1M")

    def test_incremental_refresh_replaces_partial_bucket(self):
        cached = quotes.snapshot(self.rows, self.now)
        latest = self.rows[-1][0]
        recent = [[latest,1,6,2,6,10], [latest+300,2,7,6,3,5]]
        with patch.object(quotes, "request_json", return_value=recent) as fetch:
            now = self.now + 300
            rows = quotes.candles("Coinbase", "BTC", now, "24H", cached)
            self.assertIn(f"start={latest}&", fetch.call_args.args[0])
            self.assertEqual(quotes.snapshot(rows, now)["bars"], self.rows[1:-1]+recent)
            cached["exchange"] = "Kraken"
            fetch.return_value = self.rows
            self.assertEqual(quotes.candles("Coinbase", "BTC", now, "24H", cached), self.rows)

    def test_incremental_after_long_break(self):
        cached = quotes.snapshot(self.rows, self.now)
        resume = self.rows[-1][0]
        for size in (1, 213, 214, 287, 288):
            recent = [[resume+i*300, 1, 6, 2, 6, 10] for i in range(size)]
            now = recent[-1][0] + 30
            with self.subTest(size=size), patch.object(quotes, "request_json", return_value=recent[::-1]):
                rows = quotes.candles("Coinbase", "BTC", now, cached=cached)
                expected = (self.rows[:-1] + recent)[-288:]
                self.assertEqual(quotes.snapshot(rows, now)["bars"], expected)
        for bad in (recent[1:-1], recent[:100]+recent[101:-1], recent[:-2]+recent[-3:-2]):
            with patch.object(quotes, "request_json", return_value=bad):
                with self.assertRaises((ValueError, KeyError)):
                    rows = quotes.candles("Coinbase", "BTC", now, cached=cached)
                    quotes.snapshot(rows, now)

    def test_legacy_volume_checked_at_snapshot_end(self):
        self.rows[-1][5] = 0
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "btc.json"
            for age in (299, 300):
                end = self.rows[-1][0] + age
                path.write_text(json.dumps(dict(bars=self.rows, end=end)))
                self.assertEqual(bool(quotes.read_cache(path, "BTC", now=end+3600)), age < 300)

    def test_kraken_month(self):
        step, count = quotes.window("30D", "Kraken")
        self.assertEqual((step, count), (14400, 180))
        last = self.now // step * step
        rows = [[last-i*step, 1, 5, 2, 4, 8] for i in range(count)]
        self.assertEqual(quotes.snapshot(rows, self.now, "30D", "Kraken")["bars"], rows[::-1])
        with self.assertRaises(ValueError):
            quotes.snapshot(rows, self.now, "30D", "Coinbase")
