from datetime import datetime, timedelta, timezone
import json
import random
import sys
import time
from pathlib import Path
from PySide6.QtCore import QObject, QUrl, Qt, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtQml import QQmlComponent
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QSignalSpy, QTest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.quotes import snapshot, window

def fixture(trend, period="24H", exchange="Coinbase"):
    step, count = window(period, exchange)
    rng = random.Random(147)
    end = int(time.time()) // step * step - step
    price = 48000
    rows = []
    for i in range(count):
        close = price + trend + rng.gauss(0, 76)
        rows.append([end-(count-1-i)*step, min(price,close)-rng.random()*60,
                     max(price,close)+rng.random()*60,price,close,rng.random()**3*40+2])
        price = close
    return json.dumps(dict(snapshot(rows[::-1], end+step, period, exchange), period=period, exchange=exchange))

app = QGuiApplication([])
w = QQuickView()
w.setSource(QUrl.fromLocalFile(str(Path(__file__).with_name('Preview.qml').resolve())))
root = w.rootObject()
assert root, w.errors()
errors=[]
def record(level, context, message):
    print(message)
    errors.append(message)
qInstallMessageHandler(record)
regression = QQmlComponent(w.engine(), QUrl.fromLocalFile(str(Path(__file__).with_name("Regressions.qml").resolve())))
feed = regression.create()
assert feed is not None, regression.errors()
asset_data = (Path(__file__).resolve().parents[1]/"assets.json").read_text()
feed.setProperty("inputAssets",asset_data)
assert feed.run(), errors
print("Feed, seasons and chart regressions OK")
astronomy = QQmlComponent(w.engine(), QUrl.fromLocalFile(str(Path(__file__).with_name("SkyReference.qml").resolve())))
sky_reference = astronomy.create()
assert sky_reference is not None, astronomy.errors()
compared = sky_reference.run(Path(__file__).with_name("sky_reference.json").read_text())
assert compared == 60 and not errors, errors
print("Sun and Moon match JPL Horizons OK")
out = Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
def wait_until(condition, timeout_ms=2500):
    deadline = time.monotonic() + timeout_ms / 1000
    while not condition():
        if time.monotonic() > deadline:
            return False
        QTest.qWait(15)
    return True


selection = QQmlComponent(w.engine(), QUrl.fromLocalFile(str(Path(__file__).with_name("Selection.qml").resolve())))
channel = selection.create()
assert channel is not None, selection.errors()
assert wait_until(lambda: channel.property("scene") == "BTC")
channel.switchPair()
QTest.qWait(50)
assert channel.property("scene") == "BTC"
channel.receive()
assert wait_until(lambda: channel.property("scene") == "ETH")
channel.switchPair()
channel.setProperty("failed", True)
assert wait_until(lambda: channel.property("scene") == "")
print("Scene selection during refresh and failure OK")


def grab(name):
    QTest.qWait(170)
    image = w.grabWindow()
    assert image.save(str(out/(name+'.png')))
    image.scaledToWidth(600,Qt.SmoothTransformation).save(str(out/(name+'-small.png')))
    image.scaled(272,153,Qt.IgnoreAspectRatio,Qt.SmoothTransformation).save(str(out/(name+'-tile.png')))
    assert root.property('loaded') == 1
    print(name,root.property('displayed'))
    return image

root.setProperty("inputAssets",asset_data)
root.setProperty("inputRows",'{"bars":"bad"}')
assert not root.property("valid")
root.setProperty("motion",False)
root.setProperty("inputRows",fixture(8))
assert root.property("valid")
w.show()
QTest.qWait(350)
root.setProperty("centerQuoteTime", True)
grab("centered-aurora")
block = root.findChild(QObject, "quoteTimeBlock")
assert 0 < block.width() < w.width()/2 and abs(block.x() + block.width()/2 - w.width()/2) <= 1
root.setProperty("centerQuoteTime", False)
exchange_label = root.findChild(QObject, "exchangeLabel")
assert exchange_label and exchange_label.property("text") == "Coinbase"
default_margin = round(root.height() * .021)
assert abs(root.height() - exchange_label.y() - exchange_label.height() - default_margin) < 1
assert root.setProperty("exchangeBottomMargin", 64)
assert abs(root.height() - exchange_label.y() - exchange_label.height() - 64) < 1
root.setProperty("exchangeBottomMargin", default_margin)
root.setProperty("motion", True)
for exchange in ("Kraken", "Bitstamp", "Coinbase"):
    data = json.loads(fixture(8))
    data["exchange"] = exchange
    root.setProperty("inputRows", json.dumps(data))
    assert root.property("changing") and not root.property("softness")
    assert wait_until(lambda: not root.property("changing"))
    assert exchange_label.property("text") == exchange
    grab("source-"+exchange)
root.setProperty("motion", False)
modes=["Aurora","Landscape","Zen","Terminal","Blueprint"]
for period, exchange in (("1H","Coinbase"), ("7D","Bitstamp"), ("30D","Kraken"), ("30D","Coinbase")):
    root.setProperty("motion", True)
    previous_period = root.property("period")
    root.setProperty("period",period)
    root.setProperty("inputRows",fixture(4,period,exchange))
    assert root.property("valid") and root.property("changing")
    assert root.property("refocus") == (period != previous_period)
    assert wait_until(lambda: not root.property("changing"))
    root.setProperty("motion", False)
    for mode in modes:
        root.setProperty("mode",mode)
        grab(mode+"-"+period+"-"+exchange)
    root.setProperty("mode","Aurora")
root.setProperty("period","24H")
root.setProperty("inputRows",fixture(8))


def aurora_visible(frame, rising):
    # At 16:9 the plot starts at 37.4% height. Sample only the sky above
    # it, clear of the quote and clock. A tinted background is not enough:
    # look for local increases in trend colour across several rows.
    if frame.isNull():
        return False
    sample = frame.scaled(96, 54, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    sign = 1 if rising else -1

    def tone(x, y):
        c = sample.pixelColor(x, y)
        return sign * (c.green() - c.red())

    lit_rows = 0
    for y in range(3, 18):
        bright = 0
        for x in range(34, 80):
            value = tone(x, y)
            if value > 50 and value - tone(x, y - 3) > 32:
                bright += 1
        if bright >= 3:
            lit_rows += 1
    return lit_rows >= 5


check_glow = app.platformName() == "xcb"
if not check_glow:
    print(f"SKIP Aurora glow on {app.platformName()}: pixel check requires xcb "
          "(offscreen captures can be stale)")


for direction,trend in [("",8),("-down",-10)]:
    root.setProperty("inputRows",fixture(trend))
    for mode in modes:
        root.setProperty("mode",mode)
        assert root.property('displayed') == mode
        frame = grab(mode+direction)
        assert exchange_label.property("text") == "Coinbase"
        if mode == "Aurora":
            if check_glow:
                rising = trend > 0
                expected = "green" if rising else "red"
                if not aurora_visible(frame, rising):
                    assert wait_until(lambda: aurora_visible(w.grabWindow(), rising), 3500), (
                        f"Missing {expected} Aurora glow above the plot")
                print(f"Aurora glow above the plot: {expected} OK")
            for text, color in [("HIGH", "#67f6ae"), ("LOW", "#ff6879")]:
                marker = root.findChild(QObject, text.lower()+"Marker")
                label = next(item for item in marker.findChildren(QObject) if item.property("text")==text)
                assert label.property("color").name() == color

# Hold one snapshot while moving only the local clock, including offline use.
root.setProperty("mode","Landscape")
red = root.property("marker")
assert red.red() > red.green()
day = (datetime.now() - timedelta(days=1)).replace(second=0, microsecond=0)
def clock(hour, minute=0):
    root.setProperty("now",day.replace(hour=hour,minute=minute).timestamp()*1000)

clock(1)
night = grab("night")
assert root.property("sunlight")==0
# A deep market drop must not dim the stars. Sample clear sky between
# the quote and moon, above the ridge, at the same local time.
def star_pixels(frame):
    patch = frame.copy(540, 0, 320, 220).convertToFormat(QImage.Format_Grayscale8)
    return sum(value > 88 for value in patch.constBits().cast("B"))

reference_rows = root.property("inputRows")
for period in ("7D", "30D"):
    root.setProperty("period", period)
    root.setProperty("inputRows", fixture(-100, period))
    assert root.property("valid")
    frame = grab("night-drop-" + period)
    # A slow renderer may still be displaying the previous canvas after the first grab.
    sky_ready = wait_until(lambda: star_pixels(w.grabWindow()) > 5, 3500)
    if not sky_ready:
        frame = w.grabWindow()
        print("Sky diagnostics", frame.size(), frame.devicePixelRatio(), root.property("sunlight"),
              "night pixels", star_pixels(night), "drop pixels", star_pixels(frame))
        sample = frame.scaled(64, 24).convertToFormat(QImage.Format_Grayscale8)
        for row in range(sample.height()):
            print("".join(" .:-=+*#%@"[min(9, sample.pixelColor(x, row).red()//12)] for x in range(sample.width())))
    assert sky_ready, period
    assert root.findChild(QObject, "landscapeForest").property("y") > 0
root.setProperty("period", "24H")
root.setProperty("inputRows", reference_rows)
clock(6,40)
grab("dawn")
clock(9)
morning = grab("morning")
east, lower = root.property("sunX"),root.property("sunY")
clock(12)
noon = grab("noon")
noon_x, noon_y = root.property("sunX"),root.property("sunY")
assert noon != morning and noon != night and root.property("sunlight")==1
assert east < noon_x and lower > noon_y
clock(15)
grab("afternoon")
assert root.property("sunX") > noon_x and root.property("sunY") > noon_y
clock(17,10)
grab("sunset")
clock(18)
assert root.property("sunlight")==0
clock(12)
root.setProperty("inputRows",fixture(8))
green = root.property("marker")
assert green.green() > green.red()
assert (noon_x,noon_y) == (root.property("sunX"),root.property("sunY"))
grab("noon-up")

def sky(lat, lon, instant):
    root.setProperty("city", {"lat": lat, "lon": lon})
    root.setProperty("now", datetime.fromisoformat(instant).timestamp()*1000)

sky(69.65, 18.96, "2024-06-21T00:00Z")
assert root.property("sunlight") == 1
grab("midnight-sun")
sky(69.65, 18.96, "2024-12-21T11:00Z")
assert root.property("sunlight") == 0
grab("polar-winter")
sky(51.5, 0, "2024-03-25T00:00Z")
assert root.property("moonFraction") > .99 and root.property("moonVisible") == 1
grab("full-moon")
sky(51.5, 0, "2024-04-08T18:00Z")
assert root.property("moonFraction") < .01
sky(51.5, 0, "2024-03-25T12:00Z")
assert root.property("moonVisible") == 0 and root.property("sunlight") == 1
for month in (1, 5, 7, 10):
    root.setProperty("city", {"lat":55.75,"lon":37.62,"climate":"Dfb"})
    root.setProperty("now",datetime(2024,month,12,9,tzinfo=timezone.utc).timestamp()*1000)
    grab("moscow-"+str(month))
root.setProperty("now",datetime(2024,1,25,21,tzinfo=timezone.utc).timestamp()*1000)
grab("winter-moon")

def paints(layer):
    item = root.findChild(QObject, "landscape"+layer)
    assert item
    return QSignalSpy(item.painted)

# Frequent host ticks at twilight should leave the cached sky alone.
sky_paints = paints("Sky")
dawn = datetime(2026,12,21,5,30,tzinfo=timezone.utc).timestamp()*1000
root.setProperty("now", dawn)
assert wait_until(lambda: sky_paints.count() > 0)
baseline = sky_paints.count()
for dt in range(250,5000,250):
    root.setProperty("now", dawn+dt)
    QTest.qWait(10)
assert sky_paints.count() == baseline
root.setProperty("now", dawn+5000)
assert wait_until(lambda: sky_paints.count() == baseline+1)
root.setProperty("now", dawn+4750)
assert wait_until(lambda: sky_paints.count() == baseline+2)
root.setProperty("city", {"lat":51.5,"lon":0})
assert wait_until(lambda: sky_paints.count() == baseline+3)

root.setProperty("city", None)
clock(12)
# Finish the winter-to-classic terrain repaint before timing a price slide.
QTest.qWait(350)
root.setProperty("motion",True)
root.setProperty("inputRows",fixture(-10))
# Wait for the first changing frame instead of assuming a fixed GPU latency.
assert wait_until(lambda: root.property("slideProgress")>0)
assert root.property("marker") not in (red, green)
assert wait_until(lambda: root.property("marker")==red)
root.setProperty("mode","Blueprint")
assert wait_until(lambda: root.property("softness") > .95)
assert root.property("elapsed") > 600
assert wait_until(lambda: root.property("displayed")=="Blueprint")
assert root.property("elapsed") >= 1700
root.setProperty("now",time.time()*1000)
root.setProperty("motion",True)
root.setProperty("inputRows",fixture(4))
QTest.qWait(260)
root.setProperty("mode","Zen")
QTest.qWait(220)
assert root.property('changing') and root.property('loaded') == 2
assert root.property("softness") > 0 and root.property("blurLayer")
root.setProperty("mode","Landscape")
root.setProperty("mode","Aurora")
assert wait_until(lambda: root.property("displayed") == "Aurora" and not root.property("changing"), 5500)
grab("back")
root.setProperty("mode","Terminal")
QTest.qWait(170)
root.setProperty("motion",False)
QTest.qWait(110)
assert root.property('displayed') == 'Terminal'
assert not root.property("softness") and not root.property("blurLayer")
# Legacy untagged snapshots are BTC-only. A late reply cannot supply the wrong pair.
root.setProperty("symbol","ETH")
root.setProperty("inputRows",fixture(1))
assert not root.property("valid")

def pair(symbol,trend=2):
    data = json.loads(fixture(trend))
    data["symbol"] = symbol
    target = {"ETH": 3482.57, "SOL": 142.38, "BTC": 47935.03}[symbol]
    factor = target / data["bars"][-1][4]
    for b in data["bars"]:
        b[1:5] = [round(v*factor, 2) for v in b[1:5]]
    return json.dumps(data)

root.setProperty("inputRows",pair("SOL"))
assert not root.property("valid")
for symbol,price in [("ETH","3,482.57"),("SOL","142.38"),("BTC","47,935")]:
    root.setProperty("symbol",symbol)
    root.setProperty("inputRows",pair(symbol))
    assert root.property("formatted")==price
    assert root.property("sceneSymbol")==symbol
    for mode in modes:
        root.setProperty("mode",mode)
        assert root.property("displayedSymbol")==symbol
        if symbol!="BTC":
            grab(mode+"-"+symbol)

root.setProperty("motion",True)
root.setProperty("symbol","ETH")
root.setProperty("inputRows",pair("ETH"))
QTest.qWait(120)
assert root.property("changing") and root.property("sceneSymbol")=="BTC"
assert root.property("refocus")
root.setProperty("symbol","SOL")
root.setProperty("inputRows",pair("SOL",-6))
root.setProperty("mode","Zen")
assert wait_until(lambda: root.property("sceneSymbol")=="SOL" and root.property("displayed")=="Zen",5500)
assert root.property("loaded")==1
root.setProperty("motion",False)
root.setProperty("symbol","ETH")
root.setProperty("inputRows",pair("ETH"))
assert root.property("sceneSymbol")=="ETH" and not root.property("changing")
root.setProperty('now',(time.time()+901)*1000)
w.setResizeMode(QQuickView.SizeRootObjectToView)
for size in [(700,1150),(2000,760)]:
    w.resize(*size)
    for mode in modes:
        root.setProperty('mode',mode)
        grab(mode+str(size[0]))
        end = root.property("sceneEnd")
        for age in (-61, -60, 899, 900):
            root.setProperty("now", (end + age) * 1000)
            assert root.property("stale") == (age < -60 or age >= 900), (mode, age)
        block = root.findChild(QObject, "quoteTimeBlock")
        assert block and block.property("visible")
        original = block.x()
        assert original + block.width() > size[0] * .9
        root.setProperty("centerQuoteTime", True)
        grab("centered-stale-" + mode + str(size[0]))
        assert 0 < block.width() < size[0]/2 and abs(block.x() + block.width()/2 - size[0]/2) <= 1
        assert block.property("visible") and root.property("stale")
        root.setProperty("centerQuoteTime", False)
        assert abs(block.x() - original) <= 1
# Holding a covered screen stops ambient work and drops intermediate updates.
root.setProperty("mode","Aurora")
root.setProperty("motion",True)
assert root.property("ambientInterval")==96
# A failed cold fetch can hide a panel while its previous scene is still loaded.
saved_rows = root.property("inputRows")
root.setProperty("inputRows", "")
assert not root.property("animate")
held = root.property("phase")
QTest.qWait(240)
assert root.property("phase") == held
root.setProperty("inputRows", saved_rows)
assert root.property("animate")
assert wait_until(lambda: root.property("phase")>0)
root.setProperty("suspended",True)
phase = root.property("phase")
old_now = root.property("sceneTime")
root.setProperty("now",time.time()*1000)
root.setProperty("symbol","SOL")
# Leave room for two forward ticks within the last candle.
partial = json.loads(pair("SOL"))
partial["end"] -= 20
root.setProperty("inputRows",json.dumps(partial))
root.setProperty("mode","Landscape")
QTest.qWait(420)
assert root.property("phase")==phase and root.property("sceneTime")==old_now
assert root.property("sceneSymbol")=="ETH" and root.property("displayed")=="Aurora"
root.setProperty("suspended",False)
assert wait_until(lambda: root.property("displayed")=="Landscape" and root.property("animate"))
assert not root.property("changing") and root.property("sceneSymbol")=="SOL"
assert root.property("sceneTime")==root.property("now")
QTest.qWait(200)

# A tick inside a candle must move the graph, without repainting terrain.
sky,forest,ridge = [paints(name) for name in ("Sky","Forest","Ridge")]
data = json.loads(root.property("inputRows"))
data["end"] += 10
data["bars"][-1][4] += .001
root.setProperty("inputRows",json.dumps(data))
assert wait_until(lambda: root.property("slideProgress")==1)
QTest.qWait(120)
assert not root.property("changing") and not root.property("softness")
assert ridge.count()>1 and sky.count()==0 and forest.count()==0, (ridge.count(), sky.count(), forest.count())
root.setProperty("suspended",True)
count = ridge.count()
data["end"] += 5
root.setProperty("inputRows",json.dumps(data))
QTest.qWait(250)
assert ridge.count()==count and root.property("sceneEnd")!=data["end"]
root.setProperty("suspended",False)
assert wait_until(lambda: root.property("sceneEnd")==data["end"] and ridge.count()>count)
assert root.property("slideProgress")==1
print("Coverage, ambient timing, cached layers and resume OK")
assert not errors, errors[:2]
w.close()
print('OK')
