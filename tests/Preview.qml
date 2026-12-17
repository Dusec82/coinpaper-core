import QtQuick
import ".."
import "../Market.js" as Market
import "../Sky.js" as Sky

Stage {
    id: preview
    readonly property bool blurLayer: layer.enabled
    width: 1536
    height: 864
    property string period: "24H"
    property string inputRows
    property string inputAssets
    property string symbol: "BTC"
    readonly property var catalog: inputAssets ? Market.assets(inputAssets) : ({})
    onInputRowsChanged: quote = Market.read(inputRows,Date.now()/1000,symbol,catalog[symbol].decimals,period)
    readonly property string formatted: quote ? Market.money(quote.price,quote) : ""
    readonly property string sceneSymbol: front.item && front.item.quote ? front.item.quote.symbol : ""
    readonly property var clock: Sky.position(now, width/height, city)
    readonly property real moonFraction: clock.moon ? clock.moon.fraction : -1
    readonly property real moonVisible: clock.moon ? clock.moon.visible : 0
    readonly property real sunX: clock.x
    readonly property real sunY: clock.y
    readonly property real sunlight: clock.visible
    readonly property real slideProgress: displayed === "Landscape" && front.item ? front.item.t : -1
    readonly property color marker: displayed === "Landscape" && front.item
                                    ? front.item.beaconColors.line : "transparent"
    readonly property real phase: displayed === "Aurora" && front.item ? front.item.phase : -1
    readonly property int ambientInterval: displayed === "Aurora" && front.item ? front.item.ambientInterval : 0
    readonly property double sceneEnd: front.snapshot ? front.snapshot.end : 0
    readonly property bool valid: !!quote
    readonly property bool stale: !!front.item && front.item.stale
}
