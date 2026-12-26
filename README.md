# Coinpaper Core · 0.1.3

[Русский](README.ru.md) · [Origin and licenses](ORIGIN.md)

Reusable Qt Quick scenes, market data and offline city search for Linux wallpapers.
The package includes a standalone preview. It does not install a desktop plugin.

## Run

For the preview use Python 3 with SQLite, PySide6 (Qt Quick, Shapes and Effects),
a working graphics context and system time zone data. Tested with Python 3.14.10
and Qt/PySide6 6.12.1 on Linux. Earlier versions have not been qualified.
Use Adwaita Sans and JetBrainsMono Nerd Font to match the reference typography.

```sh
cache=$(mktemp -d)
python demo.py --cache-dir "$cache" --scene Landscape --city Moscow --symbol BTC --period 24H
python demo.py --cache-dir "$cache" --offline --capture frame.png
```

The first command opens a window. Close it after a price appears. The second
renders Aurora from the same cache. Other scenes are Zen, Terminal and Blueprint.
Use BTC, ETH or SOL with 1H, 24H, 7D or 30D. A capture can use cached data
when the network fails. Check stdout for the source and end time.

## Integration

With a city selected, Landscape samples the sky on the first frame, then
on the first clock tick at least five seconds after each sample. A clock
rollback updates it immediately. Quotes and animations keep the host cadence.
The view faces south, or north for a city south of the equator. There the Sun
rises on the right and sets on the left.

- Set `Stage.centerQuoteTime` to true to center the quote timestamp and stale warning at the top. The default keeps them at the right edge.
- Set `Stage.exchangeBottomMargin` in scene pixels to keep the exchange label above a desktop panel. The default is 2.1% of the scene height.
- Load Stage.qml with its sibling files and data directory. Supply mode, city,
  width, height, now (Unix milliseconds), motion, suspended and localized staleText.
  Pass a validated quote from Market.read (clock in Unix seconds). See Demo.qml.
  Data becomes stale at 900 seconds or when its timestamp is more than
  60 seconds ahead of the clock. After a clock rollback, FeedState accepts
  a valid replacement for such a future quote even if its timestamp is earlier.
  Use SceneSelection.qml to retain the old
  scene while another pair loads. Its channel supplies selectedQuote, polling and failed.
- Run `python scripts/quotes.py --cache-dir "$cache" BTC 24H` per active pair.
  It emits one JSON snapshot with symbol, period, exchange, end (Unix seconds)
  and bars ordered by time. Each bar contains start seconds, low, high, open,
  close and volume. Python callers can use scripts.quotes.refresh, cache_path
  and read_cache. A failed refresh exits nonzero and preserves the last good file.
- If all venues fail and at least two HTTP clocks agree within a minute but differ from the computer by at least five minutes, refresh raises ClockSkewError (a ValueError). The CLI exits with code 3 and writes a hint to stderr. Show “Check the system date and time” and retry normally. Missing or conflicting evidence leaves the generic error. No extra network requests are made. Only the caller performing the requests gets this hint. Concurrent waiters keep the generic failure.
- Share one subscription per pair and cache directory. Overlapping refreshes
  share the result via Linux file locks. Hosts own scheduling, connectivity,
  cancellation, windows, settings and updates. The demo polls every minute.
- Online requests send the instrument, interval and time bounds as applicable
  to Coinbase, then Kraken and Bitstamp on failure. No credentials are required.
  City lookup stays local. Use `python scripts/cities.py Moscow` or scripts.cities.search.
- After 5 minutes without reported trading volume, try the next exchange.
  Python and QML check cached volume at the snapshot end, so offline time
  alone never invalidates a good snapshot. Count from the end of the last
  positive-volume candle. Large candles can
  hide shorter interruptions. A flat price alone does not trigger a switch.
  Use one complete history per exchange and retry Coinbase on each refresh.
  If no exchange qualifies, keep the previous cache. Historical gaps remain
  visible when returning to the original exchange.

## Verify

Compiled shaders are included. Rebuilding requires Bash and matching Qt 6
Shader Tools. Set QSB to the executable path if needed. Graphics tests use
OpenGL with an available display and GNU timeout. Tests use synthetic quotes.

```sh
./build.sh
python -B -m unittest discover -s tests -v
./tests/run "$(mktemp -d)"
```

## Release checks

`runtime.txt` lists the files for bundled editions. Validate a release with
`python3 tools/check_release.py v0.1.3`, rebuild the shaders and run
the tests above. GitHub repeats these checks when a release is published.

KDE and Omarchy check public Core releases twice daily. Each edition opens
a pull request against its own `develop` branch after Core verification
succeeds. To check immediately, run the edition's update workflow with
both inputs empty.

Scheduled checks use the built-in GitHub token. KDE can also receive a
`repository_dispatch` event from Core when `KDE_DISPATCH_TOKEN` is configured.
Scope that token to the KDE repository with Contents write permission.
Omarchy uses scheduled checks. Merging and publishing each edition are
separate steps.
