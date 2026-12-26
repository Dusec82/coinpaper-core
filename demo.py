"""Standalone Qt Quick host for the shared scenes."""
import argparse
import json
from pathlib import Path
import sys
import time

from PySide6.QtCore import QProcess, QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView

from scripts import quotes
from scripts.cities import search

ROOT = Path(__file__).resolve().parent
MODES = ("Aurora", "Landscape", "Zen", "Terminal", "Blueprint")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", choices=MODES, default="Aurora")
    parser.add_argument("--city", default="Moscow")
    parser.add_argument("--symbol", choices=quotes.ASSETS, default="BTC")
    parser.add_argument("--period", choices=quotes.WINDOWS, default="24H")
    parser.add_argument("--cache-dir", required=True, type=Path)
    parser.add_argument("--offline", action="store_true", help="read only the last snapshot")
    parser.add_argument("--capture", type=Path, help="save a frame and exit")
    args = parser.parse_args()
    cities = search(args.city)
    if not cities:
        parser.error("city not found")
    app = QGuiApplication([sys.argv[0]])
    view = QQuickView()
    view.setResizeMode(QQuickView.SizeRootObjectToView)
    view.setSource(QUrl.fromLocalFile(str(ROOT / "Demo.qml")))
    stage = view.rootObject()
    if stage is None:
        return 1
    for name, value in dict(inputAssets=json.dumps(quotes.ASSETS), motion=not args.capture,
                            city=cities[0], mode=args.scene, symbol=args.symbol,
                            period=args.period).items():
        stage.setProperty(name, value)

    def tick():
        stage.setProperty("now", int(time.time()*1000))

    def show(data, source):
        tick()
        stage.setProperty("inputRows", json.dumps(data))
        if not stage.property("valid"):
            raise ValueError("invalid snapshot")
        view.setTitle(f"Coinpaper · {args.symbol} {args.period} · {source}")
        print(source, data.get("exchange", "Coinbase"), data["end"], flush=True)

    target = quotes.cache_path(args.cache_dir, args.symbol, args.period)
    cached = quotes.read_cache(target, args.symbol, args.period)
    if cached:
        show(cached, "cache")
    elif args.offline:
        parser.error("no valid cached snapshot for this pair")
    else:
        view.setTitle("Coinpaper · Loading…")
    view.show()

    def capture():
        ok = stage.property("valid") and view.grabWindow().save(str(args.capture))
        app.exit(0 if ok else 1)

    worker = QProcess()
    retry = QTimer()
    retry.setSingleShot(True)
    deadline = QTimer()
    deadline.setSingleShot(True)
    deadline.timeout.connect(worker.kill)

    def update():
        worker.start(sys.executable, [str(ROOT / "scripts/quotes.py"), "--cache-dir",
                                     str(args.cache_dir), args.symbol, args.period])
        deadline.start(20000)

    def finished(code, status):
        deadline.stop()
        raw = bytes(worker.readAllStandardOutput())
        worker.readAllStandardError()
        if code == 0 and status == QProcess.NormalExit:
            show(json.loads(raw), "live")
        else:
            message = ("Check the system date and time"
                       if status == QProcess.NormalExit and code == quotes.CLOCK_EXIT
                       else "Feed unavailable")
            view.setTitle(f"Coinpaper · {message}")
            print(message, file=sys.stderr)
        if args.capture:
            QTimer.singleShot(550, capture)
        else:
            retry.start(60000)

    clock = QTimer()
    clock.timeout.connect(tick)
    clock.start(60000)
    if args.offline:
        if args.capture:
            QTimer.singleShot(550, capture)
    else:
        retry.timeout.connect(update)
        worker.finished.connect(finished)
        update()
    result = app.exec()
    if worker.state() != QProcess.NotRunning:
        worker.kill()
        worker.waitForFinished()
    return result


if __name__ == "__main__":
    sys.exit(main())
