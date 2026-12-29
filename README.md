# Coinpaper Core · 0.1.6

[Русский](README.ru.md) · [Origin and licenses](ORIGIN.md)

Reusable Qt Quick scenes, market data and offline city search for Linux wallpapers.
The package includes a standalone preview. It does not install a desktop plugin.

## Scene changes in 0.1.6

- In Landscape, moonlit rock faces stand out more clearly against distant slopes and mist. At twilight, the contrast follows the balance of sunlight and moonlight.
- Clouds softly dim the part of the Moon they cover. The effect stays close to the lunar disc.

## Scene changes in 0.1.5

Aurora restores sharp edges on both sides of the chart fill. This removes the vertical seam seen at fractional scales and keeps the halo around the latest price point.

## Scene changes in 0.1.4

- Aurora fades the fill at both ends of the chart and adds a halo to the latest price point.
- Blueprint keeps the high and low labels clear of the reticle.
- Terminal adds a price scale and highlights the current price during updates.
- Landscape lights the mountains according to the Sun and Moon. Stars vary in brightness and color, the dark part of the Moon catches faint light, and the beacon adapts to the time of day.
- Pausing a chart stops its color transition and immediately shows the target color.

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
- If no venue supplies a valid snapshot, `refresh` can raise `ClockSkewError`
  (a subclass of `ValueError`). At least two venues must supply usable time
  samples. **All** samples must agree within 60 seconds and each must differ
  from local time by at least five minutes.
- Core uses the HTTP `Date` and `Age` headers from existing requests. HTTP
  4xx/5xx and TLS failures supply no samples. A missing `Age` counts as zero,
  so multiple stale responses without it can trigger a false hint.
- The CLI exits with code 3 and writes “Check the system date and time” to
  stderr. The demo shows the same English hint. Hosts should localize it and
  retry normally. Only the requesting process gets the hint. Concurrent
  waiters receive a generic failure even if an older snapshot is cached.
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
`python3 tools/check_release.py v0.1.6`, rebuild the shaders and run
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
