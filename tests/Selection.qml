import QtQuick
import ".."

QtObject {
    id: feed
    property bool polling: true
    property bool failed: false
    property var selectedQuote: ({symbol:"BTC"})
    property SceneSelection selection: SceneSelection { channel: feed }
    readonly property string scene: selection.shown ? selection.shown.symbol : ""
    function switchPair() { selectedQuote = null }
    function receive() { selectedQuote = {symbol:"ETH"} }
}
