"""Render public screenshots with deterministic quotes, cities and timestamps."""
from datetime import datetime
import json
import os
from pathlib import Path
import random
import sys
import time

from PySide6.QtCore import QObject, QUrl, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.cities import search
from scripts.quotes import snapshot


def sample(symbol, trend, end):
    rng = random.Random(147)
    price, rows = 48000, []
    for i in range(288):
        close = price + trend + rng.gauss(0, 76)
        rows.append([end-(288-i)*300, min(price,close)-rng.random()*60,
                     max(price,close)+rng.random()*60,price,close,rng.random()**3*40+2])
        price = close
    factor = {"ETH": 3482.57, "SOL": 142.38, "BTC": 47935.03}[symbol] / price
    for row in rows:
        row[1:5] = [round(v*factor, 2) for v in row[1:5]]
    return json.dumps(dict(snapshot(rows, end), symbol=symbol, exchange="Coinbase"))


def configure(scene, mode, symbol, trend, timestamp):
    end = int(datetime.fromisoformat(timestamp).timestamp())
    scene.setProperty("motion", False)
    scene.setProperty("inputAssets", (ROOT / 'assets.json').read_text())
    scene.setProperty("city", search("Moscow")[0])
    scene.setProperty("symbol", symbol)
    scene.setProperty("mode", mode)
    scene.setProperty("now", end*1000)
    scene.setProperty("inputRows", sample(symbol,trend,end))
    assert scene.property("valid") and scene.property("displayedSymbol") == symbol
    assert scene.property("displayed") == mode and not scene.property("stale")


def capture(component, path, *scenes):
    view = QQuickView()
    view.setSource(QUrl.fromLocalFile(str(ROOT / 'tests' / component)))
    root = view.rootObject()
    assert root, view.errors()
    if len(scenes) == 1:
        configure(root, *scenes[0])
    else:
        for name, config in zip(("leftDisplay", "rightDisplay"), scenes):
            configure(root.findChild(QObject, name), *config)
    view.show()
    QTest.qWait(550)
    frame = view.grabWindow()
    assert frame.width() == 1536*len(scenes) and frame.height() == 864
    assert frame.save(str(path))
    view.close()
    print(path.name)
    return frame


if __name__ == '__main__':
    os.environ["TZ"] = "Europe/Moscow"
    time.tzset()
    app = QGuiApplication([])
    out = Path(sys.argv[1])
    (out / 'previews').mkdir(parents=True, exist_ok=True)
    noon = '2024-07-12T09:00Z'
    winter = '2024-01-25T21:00Z'
    shots = {
        'preview': ('Aurora','BTC',8,noon),
        'aurora-down': ('Aurora','BTC',-10,noon),
        'zen': ('Zen','ETH',2,noon),
        'terminal': ('Terminal','SOL',2,noon),
        'blueprint': ('Blueprint','BTC',-10,noon),
        'landscape-night': ('Landscape','ETH',-10,winter),
        'landscape-day': ('Landscape','BTC',8,noon),
        'landscape-spring': ('Landscape','BTC',8,'2024-05-12T09:00Z'),
        'landscape-autumn': ('Landscape','BTC',8,'2024-10-12T09:00Z'),
        'landscape-winter': ('Landscape','BTC',8,'2024-01-12T09:00Z'),
    }
    for name, scene in shots.items():
        frame = capture('Preview.qml', out / (name+'.png'), scene)
        if name in ('preview','zen','terminal','blueprint','landscape-day'):
            tile = frame.scaledToWidth(272, Qt.SmoothTransformation)
            assert tile.save(str(out / 'previews' / (scene[0]+'.png')))
    capture('DualPreview.qml', out / 'multi-monitor.png',
            ('Aurora','BTC',8,winter), shots['landscape-night'])
