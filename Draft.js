.pragma library
.import "Market.js" as Market

function line(c,x,y,u,v,color,size) {
    c.beginPath()
    c.moveTo(x,y)
    c.lineTo(u,v)
    c.strokeStyle = color
    c.lineWidth = size || 1
    c.stroke()
}
function dot(c,p,r,color) {
    c.beginPath()
    c.arc(p.x,p.y,r,0,Math.PI*2)
    c.fillStyle = color
    c.fill()
}
function path(c,pts) {
    c.beginPath()
    c.moveTo(pts[0].x,pts[0].y)
    for (const p of pts) c.lineTo(p.x,p.y)
}
function trace(c,pts,color,size) {
    path(c,pts)
    c.lineWidth = size
    c.lineJoin = "round"
    c.strokeStyle = color
    c.stroke()
}
function extremeSize(v) {
    return Math.max(11,v.u*(v.portrait ? .0185 : .015))
}
function extremeMetrics(c,v,high,price,at) {
    const size=extremeSize(v)
    const tagPart=(high ? "HIGH  " : "LOW  "), money="$"+Market.money(price,v.quote)
    const timePart="  "+Market.extremeTime(v.quote,at)
    c.font=Math.round(size)+"px monospace"
    const w1=c.measureText(tagPart).width, w3=c.measureText(timePart).width
    c.font="600 "+Math.round(size)+"px monospace"
    const w2=c.measureText(money).width
    const width=w1+w2+w3
    return {size:size, tagPart:tagPart, money:money, timePart:timePart, width:width,
            half:width/2, w1:w1, w2:w2}
}
function drawExtremeText(c,m,x,by,color) {
    const x0=x-m.width/2
    c.fillStyle=color
    c.textAlign="left"
    c.font=Math.round(m.size)+"px monospace"
    c.fillText(m.tagPart,x0,by)
    c.font="600 "+Math.round(m.size)+"px monospace"
    c.fillText(m.money,x0+m.w1,by)
    c.font=Math.round(m.size)+"px monospace"
    c.fillText(m.timePart,x0+m.w1+m.w2,by)
}
function label(c,v,x,y,high,price,at) {
    const m=extremeMetrics(c,v,high,price,at), size=m.size
    const px=Math.max(v.edge+m.half, Math.min(v.width-v.edge-m.half,x))
    const offset=high ? -1 : 1
    line(c,x,y+offset*4,x,y+offset*size*1.3,"#7994a6")
    drawExtremeText(c,m,px,y+size*(offset*2.38+.35),v.blue ? "#c9e8ff" : "#b7c8ce")
}
function reference(c,v,y) {
    c.setLineDash([4,6])
    line(c,v.edge,y,v.width-v.edge,y,"rgba(196,218,237,.43)")
    c.setLineDash([])
}
// Time buckets have partial edges. Match them by timestamp and
// interpolate both grids, including the bucket sliding off the left edge.
function candleFrame(previous, current, t, edge, span, bucketSize=900) {
    const old = previous && t < 1 ? previous : current
    const from = span/old.length, to = span/current.length
    const shift = (current[0][0]-old[0][0])/bucketSize
    const bars = [], positions = [], opacity = []
    function flat(time, price) { return [time,price,price,price,price,0] }
    for (let i=-shift; i<current.length; i++) {
        const a = old[i+shift], b = current[i]
        const start = a || flat(b[0],old[old.length-1][4])
        const end = b || flat(a[0],current[0][3])
        bars.push(t === 1 ? end : end.map((n,j) => start[j]+(n-start[j])*t))
        positions.push(edge + (i+shift+.5)*from*(1-t) + (i+.5)*to*t)
        opacity.push(!a ? t : !b ? 1-t : 1)
    }
    return {bars, positions, opacity, dx: from+(to-from)*t}
}
function terminal(c,v) {
    const q=v.quote, h=v.height, w=v.width
    const frame=candleFrame(v.old && v.old.candles,q.candles,v.t,v.edge,v.span,q.bucketSize)
    const bars=frame.bars, bw=Math.max(2,frame.dx*.57), base=h*.876
    let hi=0,lo=0,maxVolume=0
    bars.forEach((b,i) => {
        if (b[2]>bars[hi][2]) hi=i
        if (b[1]<bars[lo][1]) lo=i
        maxVolume=Math.max(maxVolume,b[5])
    })
    const ceiling=bars[hi][2],floor=bars[lo][1], range=Math.max(ceiling-floor,.001*q.price)
    const y=n => v.plotTop + v.depth*(.5+((ceiling+floor)*.5-n)/range)
    const x=i => frame.positions[i]
    const glow=c.createRadialGradient(w*.84,h*.45,0,w*.84,h*.45,w*.72)
    glow.addColorStop(0,Qt.alpha(v.accent,.068))
    glow.addColorStop(1,"transparent")
    c.fillStyle=glow
    c.fillRect(0,0,w,h)
    c.setLineDash([1,5])
    const grid="rgba(169,203,220,.19)"
    for (let i=0;i<8;i++) line(c,v.edge,h*(.31+i*.068),w-v.edge,h*(.31+i*.068),grid)
    c.font=Math.round(Math.max(11,v.u*.015))+"px monospace"
    c.fillStyle="#778d9b"
    c.textAlign="center"
    const stride = {"1H":10, "24H":12, "7D":12, "30D":10}[q.period] * (v.portrait ? 2 : 1)
    for (let i=1;i<bars.length-1;i++) {
        const d=new Date(bars[i][0]*1000)
        if (bars[i][0] % (stride*q.bucketSize) === 0) {
            line(c,x(i),h*.31,x(i),base,grid)
            c.fillText(Qt.formatDateTime(d, Market.longPeriod(q) ? "dd.MM" : "HH:mm"),x(i),base+v.u*.031)
        }
    }
    c.setLineDash([])
    const baseline = v.old ? v.old.baseline*(1-v.t)+q.baseline*v.t : q.baseline
    reference(c,v,y(baseline))
    bars.forEach((b,i) => {
        c.globalAlpha=frame.opacity[i]
        const dir=b[4]>=b[3], color=dir ? "#54d3ac" : "#f47670"
        const opening=y(b[3]),close=y(b[4])
        line(c,x(i),y(b[1]),x(i),y(b[2]),color,Math.max(1,bw*.14))
        c.fillStyle=color
        c.fillRect(x(i)-bw/2,Math.min(opening,close),bw,Math.max(1,Math.abs(opening-close)))
        c.globalAlpha=.43*frame.opacity[i]
        c.fillRect(x(i)-bw/2,base,bw,-h*.087*b[5]/Math.max(.0001,maxVolume))
        c.globalAlpha=1
    })
    label(c,v,x(hi),y(ceiling),true,ceiling,bars[hi][0])
    label(c,v,x(lo),y(floor),false,floor,bars[lo][0])
}
function blueprintMarker(v,pts,high) {
    const index = high ? v.quote.hi : v.quote.lo
    if (!v.pairs || v.t >= 1) return pts[index]
    // A tween includes timestamps from both snapshots. Follow the sample
    // carrying the label's time even when several prices are identical.
    const target = v.quote.points[index][0]
    let best = 0
    for (let i=1; i<v.pairs.length; i++) {
        if (Math.abs(v.pairs[i][2]-target) < Math.abs(v.pairs[best][2]-target)) best = i
    }
    return pts[best]
}
function blueprint(c,v,pts) {
    const w=v.width,h=v.height,u=v.u, a=v.accent
    const left=v.edge*.64,top=h*.059,right=w-left,bottom=h-top
    const end=pts[pts.length-1],r=u*.141
    const glow=c.createRadialGradient(end.x,end.y,0,end.x,end.y,Math.max(w,h)*.86)
    glow.addColorStop(0,"#155182")
    glow.addColorStop(1,"#061a37")
    c.fillStyle=glow
    c.fillRect(0,0,w,h)
    const step=Math.max(8,Math.round(u*.017))
    for (let i=0;i*step<w;i++) line(c,i*step+.5,0,i*step+.5,h,Qt.alpha("#9ed6fa",i%5 ? .042 : .103))
    for (let j=0;j*step<h;j++) line(c,0,j*step+.5,w,j*step+.5,Qt.alpha("#9ed6fa",j%5 ? .042 : .103))
    c.strokeStyle="rgba(167,212,244,.36)"
    c.strokeRect(left,top,right-left,bottom-top)
    for (const x of [left,right]) for (const y of [top,bottom]) {
        line(c,x-10,y,x+10,y,"#a0d7f0")
        line(c,x,y-10,x,y+10,"#a0d7f0")
    }
    reference(c,v,pts[0].y)
    c.save()
    path(c,pts)
    const base=h*.833
    c.lineTo(end.x,base)
    c.lineTo(pts[0].x,base)
    c.closePath()
    c.clip()
    const wash=c.createLinearGradient(0,v.plotTop,0,base)
    wash.addColorStop(0,Qt.alpha(a,.2))
    wash.addColorStop(1,Qt.alpha(a,0))
    c.fillStyle=wash
    c.fillRect(0,0,w,h)
    const hatch=c.createLinearGradient(0,v.plotTop,0,base)
    hatch.addColorStop(0,Qt.alpha(a,.39))
    hatch.addColorStop(1,Qt.alpha(a,.025))
    for(let i=-h;i<w;i+=step*.63) line(c,i,base,i+h,base-h,hatch,.75)
    c.restore()
    for (const n of [11,5,1.7]) trace(c,pts,Qt.alpha(a,n>5?.045:n>2?.16:1),n*u/864)
    for (const k of [1,.76,.19,.09]) {
        c.beginPath()
        c.arc(end.x,end.y,r*k,0,Math.PI*2)
        c.strokeStyle=Qt.alpha(a,k>.2?.42:.95)
        c.stroke()
    }
    for (let i=0;i<120;i++) {
        const angle=i*Math.PI/60, x=Math.cos(angle),y=Math.sin(angle)
        const inner=r*(i%5?.976:.92)
        line(c,end.x+r*x,end.y+r*y,end.x+inner*x,end.y+inner*y,Qt.alpha(a,.65))
    }
    line(c,end.x,end.y-r*1.17,end.x,end.y+r*1.17,Qt.alpha(a,.65))
    line(c,end.x-r*1.17,end.y,w,end.y,Qt.alpha(a,.65))
    dot(c,end,u*.005,"#fffdf1")
    blueprintLabels(c,v,pts,end,r)
}

function blueHitsReticle(x0,y0,x1,y1,end,r) {
    const pad=5
    if (x0 < end.x+pad && x1 > end.x-pad && y1 > end.y-r*1.17-pad && y0 < end.y+r*1.17+pad) return true
    if (y0 < end.y+pad && y1 > end.y-pad && x1 > end.x-r*1.17-pad) return true
    const dx=Math.max(x0-end.x,0,end.x-x1), dy=Math.max(y0-end.y,0,end.y-y1)
    const minD=Math.hypot(dx,dy)
    if (minD < r*.26+4) return true
    const maxD=Math.max(Math.hypot(x0-end.x,y0-end.y),Math.hypot(x1-end.x,y0-end.y),
                        Math.hypot(x0-end.x,y1-end.y),Math.hypot(x1-end.x,y1-end.y))
    if (minD < r*1.03+5 && maxD > r*.89-4) return true
    if (minD < r*.76+5 && maxD > r*.76-5) return true
    return false
}

function blueOtherOverlap(x0,y0,x1,y1,other) {
    return !!other && x0 < other[2]+6 && x1 > other[0]-6 && y0 < other[3]+6 && y1 > other[1]-6
}

function blueFree(v,x0,y0,x1,y1,end,r,other,soft) {
    const w=v.width,h=v.height,u=v.u
    if (x0 < v.edge-5 || x1 > w-v.edge+5) return false
    if (!soft) {
        if (y0 < v.plotTop-u*.09 || y1 > h*.855) return false
        if (x1 > w-v.edge-u*.25-6 && y1 > h*.882-u*.025 && y0 < h*.882+u*.012) return false
    }
    if (blueOtherOverlap(x0,y0,x1,y1,other)) return false
    return !blueHitsReticle(x0,y0,x1,y1,end,r)
}

function blueExtendedList(minPx,maxPx,px0,by0,half,size,end,r) {
    const out=[]
    const add=(px,by) => {
        const x=Math.max(minPx,Math.min(maxPx,px))
        const dx=x-px0, dy=by-by0
        out.push([dx*dx+dy*dy*25, x, by])
    }
    const dyList=[0, size*1.6, -size*1.2, size*3.2, -size*2.4,
                  r*.35, -r*.35, r*.7, -r*.7, r*1.1, -r*1.1]
    const stepX=Math.max(12, r*.07)
    for (let di=0; di<dyList.length; di++) {
        const by=by0+dyList[di]
        for (let x=minPx; x<=maxPx+stepX; x+=stepX) add(x,by)
        add(px0,by)
        add(end.x-(r*1.03+8)-half-4,by)
        add(end.x+(r*1.03+8)+half+4,by)
        add(end.x-half-14,by)
        add(end.x+half+14,by)
    }
    return out
}

function bluePickExtended(v,list,end,r,other,half,size,soft) {
    let best=null, bestCost=Infinity
    for (let i=0; i<list.length; i++) {
        const cost=list[i][0]
        if (cost >= bestCost) continue
        const px=list[i][1], by=list[i][2]
        if (blueFree(v,px-half-4,by-size*.86-3,px+half+4,by+size*.3+3,end,r,other,soft)) {
            bestCost=cost
            best=[px,by]
        }
    }
    return best
}

function blueprintLabels(c,v,pts,end,r) {
    const q=v.quote
    let prev=null
    for (const high of [true,false]) {
        const p=blueprintMarker(v,pts,high), price=high?q.high:q.low, at=high?q.highAt:q.lowAt
        const m=extremeMetrics(c,v,high,price,at), size=m.size, half=m.half, offset=high ? -1 : 1
        const minPx=v.edge+half, maxPx=v.width-v.edge-half
        const px0=Math.max(minPx,Math.min(maxPx,p.x))
        const by0=p.y+size*(offset*2.38+.35)
        const hp=px => px-half-4, hr=px => px+half+4
        const ht=by => by-size*.86-3, hb=by => by+size*.3+3
        let chosenX=px0, chosenY=by0, found=blueFree(v,hp(px0),ht(by0),hr(px0),hb(by0),end,r,prev,false)
        if (!found) {
            // Local seed offsets keep previous placements; extended search below is not capped by them.
            const dyList=[0, size*1.6, -size*1.2, size*3.2, -size*2.4]
            const localD=[0,20,40,60,80,100,130,160,190,220,260,320]
            const dirs=p.x <= end.x ? [-1,1] : [1,-1]
            const seen={}, list=[]
            for (let di=0; di<dyList.length; di++) {
                const dy=dyList[di]
                for (let xi=0; xi<dirs.length; xi++) {
                    const dir=dirs[xi]
                    for (let k=0; k<localD.length; k++) {
                        if (!localD[k] && xi>0) continue
                        const px=Math.max(minPx,Math.min(maxPx,px0+dir*localD[k]))
                        const key=Math.round(px)+":"+Math.round(by0+dy)
                        if (seen[key]) continue
                        seen[key]=true
                        const dx=px-px0, cost=dx*dx+dy*dy*25
                        list.push([cost, px, by0+dy])
                    }
                }
            }
            list.sort((a,b)=>a[0]-b[0])
            const one=bluePickExtended(v,list,end,r,prev,half,size,false)
            if (one) { chosenX=one[0]; chosenY=one[1]; found=true }
        }
        if (!found) {
            const ext=blueExtendedList(minPx,maxPx,px0,by0,half,size,end,r)
            let one=bluePickExtended(v,ext,end,r,prev,half,size,false)
            if (!one) one=bluePickExtended(v,ext,end,r,prev,half,size,true)
            if (one) {
                chosenX=one[0]; chosenY=one[1]
            } else {
                let bestPen=Infinity
                for (let i=0; i<ext.length; i++) {
                    const px=ext[i][1], by=ext[i][2]
                    const x0=hp(px), y0=ht(by), x1=hr(px), y1=hb(by)
                    let pen=ext[i][0]
                    if (blueHitsReticle(x0,y0,x1,y1,end,r)) pen+=1e12
                    if (blueOtherOverlap(x0,y0,x1,y1,prev)) pen+=1e10
                    if (x0 < v.edge || x1 > v.width-v.edge) pen+=1e9
                    if (y0 < v.plotTop-v.u*.09 || y1 > v.height*.855) pen+=1e7
                    if (pen < bestPen) { bestPen=pen; chosenX=px; chosenY=by }
                }
            }
        }
        prev=[hp(chosenX),ht(chosenY),hr(chosenX),hb(chosenY)]
        if (Math.hypot(chosenX-px0,chosenY-by0) <= 2) {
            label(c,v,p.x,p.y,high,price,at)
            continue
        }
        line(c,p.x,p.y+offset*4,p.x,p.y+offset*size*1.3,"#7994a6")
        const tickEnd=p.y+offset*size*1.3
        const leadX=p.x < chosenX ? chosenX-half-5 : chosenX+half+5
        line(c,p.x,tickEnd,leadX,chosenY-size*.32,"rgba(121,148,166,.72)",1)
        drawExtremeText(c,m,chosenX,chosenY,"#c9e8ff")
    }
}
