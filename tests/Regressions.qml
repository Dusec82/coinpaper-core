import QtQuick
import ".."
import "../Seasons.js" as Seasons
import "../Market.js" as Market
import "../Draft.js" as Draft

FeedState {
    id: feed
    property string inputAssets
    assets: inputAssets ? Market.assets(inputAssets) : ({})
    property string cached
    onSymbolChanged: restoreQuote(cached)
    function check(ok, name) {
        if (!ok) throw new Error(name)
    }
    function sample(asset, offset) {
        const start = 1710000000 + offset
        const bars = []
        for (let i=0; i<288; ++i) {
            const price = i===1 || i===31 ? 5 : i===2 || i===32 ? 1 : 3
            bars.push([start+300*i, 1, 5, 3, price, 8])
        }
        return JSON.stringify({symbol:asset, end:start+86400, bars})
    }
    function checkSeasons() {
        const jan=Date.UTC(2024,0,20)/86400000
        const july=jan+182
        function sample(day,lat,climate) {
            return Seasons.season(day,{lat,climate})
        }
        check(Seasons.season(jan,null)===null,"no city uses classic palette")
        check(sample(jan,55,"Dfb").frost>.95,"snowy winter")
        check(sample(july,55,"Dfb").grass>.95,"green summer")
        check(sample(jan,51,"Cfb").frost<.15,"mild winter")
        check(sample(jan,-34,"Cfa").grass>sample(july,-34,"Cfa").grass,"southern summer")
        check(sample(jan,69,"Dfc").frost>sample(july,69,"Dfc").frost,"subarctic")
        for (let d=jan;d<jan+366;d++) {
            check(sample(d,25,"BWh").frost===0,"hot desert")
            check(sample(d,1,"Af").grass>.8,"evergreen tropics")
            const a=sample(d,55,"Dfb"), b=sample(d+1,55,"Dfb")
            for (const key of Object.keys(a))
                check(Math.abs(a[key]-b[key])<.06,"smooth daily transition "+key)
        }
    }
    function run(): bool {
        checkSeasons()
        refresh = false
        check(barLabel==="₿ —", "BTC placeholder")
        accept(sample("BTC",0))
        check(barLabel==="₿ $3", "BTC whole dollars")
        cached = sample("SOL",900)
        symbol = "SOL"
        check(selectedQuote && selectedQuote.symbol==="SOL", "initial cache")
        check(barLabel==="◎ $3.00", "SOL price")
        cached = sample("ETH",0)
        symbol = "ETH"
        check(selectedQuote && selectedQuote.symbol==="ETH", "older cache from another pair")
        check(barLabel==="Ξ $3.00", "ETH price")
        cached = sample("SOL",0)
        symbol = "SOL"
        check(selectedQuote && selectedQuote.symbol==="SOL", "equal timestamp across assets")
        const held = quote
        check(!Market.isStale(held.end,(held.end-60)*1000), "allow clock skew")
        check(Market.isStale(held.end,(held.end-61)*1000), "future snapshot warning")
        check(!Market.isStale(held.end,(held.end+899)*1000), "fresh until 900 seconds")
        check(Market.isStale(held.end,(held.end+900)*1000), "stale at 900 seconds")
        quote = Object.assign({}, held, {end: Math.floor(Date.now()/1000)+3600})
        check(accept(sample("SOL",0)) && quote.end===held.end, "recover after clock rollback")
        const legacy = JSON.parse(sample("BTC",0))
        delete legacy.symbol
        legacy.bars[287][5] = 0
        check(!Market.read(JSON.stringify(legacy),legacy.end), "silent cache at 300 seconds")
        legacy.end--
        check(!!Market.read(JSON.stringify(legacy),legacy.end+3600), "offline cache at 299 seconds")
        const keep = quote
        accept(sample("SOL",-300))
        check(quote===keep, "older response for same pair")
        cached = ""
        symbol = "BTC"
        check(!quote, "missing cache while paused")
        refresh = true
        cached = sample("SOL",900)
        symbol = "SOL"
        cached = sample("ETH",0)
        symbol = "ETH"
        check(quote && quote.symbol==="ETH", "cached fallback before online fetch")

        cached = ""
        symbol = "SOL"
        check(quote.symbol==="ETH" && barLabel==="◎ —", "no cross-pair price while loading")
        cached = sample("ETH",0)
        symbol = "ETH"

        const a = quote, b = Market.read(sample("ETH",300), Date.now()/1000, "ETH")
        const c = Market.read(sample("ETH",900), Date.now()/1000, "ETH")
        check(!Market.tween(b,a), "no reverse interpolation")
        check(a.candles.length===96 && b.candles.length===97 && c.candles.length===96, "fixtures")
        for (const pair of [[a,b],[b,c]]) {
            const old = pair[0].candles, next = pair[1].candles
            const offset = (next[0][0]-old[0][0])/900
            for (const t of [0,.5,1]) {
                const f = Draft.candleFrame(old,next,t,100,1700)
                const i = f.bars.findIndex(bar => bar[0]===next[47][0])
                const from = (47.5+offset)*1700/old.length, to = 47.5*1700/next.length
                check(Math.abs(f.positions[i]-(100+from*(1-t)+to*t))<.0001, "candle drift")
                check(Math.abs(f.dx-1700*((1-t)/old.length+t/next.length))<.0001, "candle width")
                if (t===0) check(f.opacity[old.length-1]===1, "outgoing candle")
                if (t===1) check(f.bars.length===next.length, "settled candles")
            }
        }
        const v = {quote:b, t:1}
        for (const high of [true,false]) {
            const i = high ? 2 : 3
            const mark = Draft.blueprintMarker(v,b.points,high)
            check(mark===b.points[i], "first tied extreme")
            const stamp = b.end-b.span+mark[0]*b.span
            check(stamp===(high ? b.highAt : b.lowAt), "marker time")
        }
        v.pairs = Market.tween(a,b)
        v.t = .5
        const mark = Draft.blueprintMarker(v,v.pairs,true)
        check(Math.abs(mark[2]-b.points[b.hi][0])<.000001, "marker during interpolation")
        return true
    }
}
