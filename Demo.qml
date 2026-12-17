import QtQuick
import "Market.js" as Market

Stage {
    width: 1536
    height: 864
    property string inputAssets
    property string inputRows
    property string symbol
    property string period
    readonly property var catalog: inputAssets ? Market.assets(inputAssets) : ({})
    readonly property bool valid: !!quote
    onInputRowsChanged: quote = Market.read(inputRows, now / 1000, symbol, catalog[symbol].decimals, period)
}
