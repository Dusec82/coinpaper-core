import QtQml
import "../Sky.js" as Sky
import "../data/SunCalc.mjs" as SunCalc

// Compare the sky with stored JPL Horizons positions. No network is used.
QtObject {
    readonly property real rad: Math.PI/180
    function near(actual, expected, tolerance, name) {
        if (!(Math.abs(actual-expected)<=tolerance))
            throw new Error(name+": "+actual+" instead of "+expected)
    }
    function turn(a, b) {
        return ((a-b)%360+540)%360-180
    }
    function checkBody(actual, azimuth, altitude, name) {
        near(turn(actual.azimuth,azimuth)*Math.cos(altitude*rad),0,.03,name+" azimuth")
        // Refraction models differ below the horizon, where nothing is drawn sharply.
        near(actual.altitude,altitude,altitude>1 ? .03 : .2,name+" altitude")
    }
    // Fixed frame positions worked out by hand, never taken from Sky.project.
    // North of the equator east is on the left. The horizon is at .455 and the
    // zenith at .105 of the height.
    // Rows are azimuth, altitude, x in a wide frame, x in a tall frame, y.
    readonly property var landmarks: [
        ["east horizon",   90,  0, .18,   .45,  .455],
        ["south horizon", 180,  0, .525,  .66,  .455],
        ["west horizon",  270,  0, .87,   .87,  .455],
        ["north horizon",   0,  0, .525,  .66,  .455],
        ["east at 30",     90, 30, .226221, .478135, .28],
        ["south at 30",   180, 30, .525,  .66,  .28],
        ["west at 30",    270, 30, .823779, .841865, .28],
        ["east at 60",     90, 60, .3525, .555, .151891],
        ["west at 60",    270, 60, .6975, .765, .151891],
        ["south-east",    150,  0, .3525, .555, .455],
        ["south-west",    210,  0, .6975, .765, .455],
        ["zenith",         90, 90, .525,  .66,  .105],
        ["zenith west",   270, 90, .525,  .66,  .105],
        ["below horizon", 180,-30, .525,  .66,  .63]
    ]
    readonly property var southern: [
        ["southern east horizon",   90,  0, .87,   .87,  .455],
        ["southern north horizon",   0,  0, .525,  .66,  .455],
        ["southern west horizon",  270,  0, .18,   .45,  .455],
        ["southern east at 30",     90, 30, .823779, .841865, .28],
        ["southern west at 60",    270, 60, .3525, .555, .151891],
        ["southern north-east",     30,  0, .6975, .765, .455],
        ["southern north-west",    330,  0, .3525, .555, .455],
        ["southern zenith",         90, 90, .525,  .66,  .105]
    ]
    function checkProjection() {
        for (const [name,azimuth,altitude,wide,tall,y] of landmarks) {
            for (const [frame,aspect,x] of [["16:9",16/9,wide],["21:9",21/9,wide],["9:16",9/16,tall]]) {
                const actual=Sky.project({azimuth,altitude},aspect)
                near(actual.x,x,1e-5,name+" "+frame+" x")
                near(actual.y,y,1e-5,name+" "+frame+" y")
                near(actual.visible,altitude>0 ? 1 : altitude<0 ? 0 : .304087,1e-5,name+" "+frame+" visibility")
            }
        }
        // South of the equator the view faces north and only x is mirrored.
        for (const [name,azimuth,altitude,wide,tall,y] of southern) {
            for (const [frame,aspect,x] of [["16:9",16/9,wide],["21:9",21/9,wide],["9:16",9/16,tall]]) {
                const actual=Sky.project({azimuth,altitude},aspect,true)
                near(actual.x,x,1e-5,name+" "+frame+" x")
                near(actual.y,y,1e-5,name+" "+frame+" y")
            }
        }
    }
    // Screen angle from the Moon to the Sun along the great circle, clockwise from the right.
    function limb(sun, moon) {
        const d=(sun[0]-moon[0])*rad, s=sun[1]*rad, m=moon[1]*rad
        return Math.atan2(Math.sin(d)*Math.cos(s),
                          Math.cos(m)*Math.sin(s)-Math.sin(m)*Math.cos(s)*Math.cos(d))/rad-90
    }
    function run(json: string): int {
        checkProjection()
        const cases=JSON.parse(json).cases
        let facing=0
        for (const c of cases) {
            const name=c.city+" "+c.time, date=new Date(c.ms)
            checkBody(SunCalc.getPosition(date,c.lat,c.lon),c.sun[0],c.sun[1],name+" Sun")
            checkBody(SunCalc.getMoonPosition(date,c.lat,c.lon),c.moon[0],c.moon[1],name+" Moon")

            // Scene coordinates are fractions of the frame, .001 is two pixels at 1080p.
            // The expected point comes from Horizons and the middle and half width of
            // the sky in each frame, see landmarks.
            const side=c.lat<0 ? 1 : -1
            const clock=Sky.position(c.ms,16/9,{lat:c.lat,lon:c.lon})
            const tall=Sky.position(c.ms,9/16,{lat:c.lat,lon:c.lon})
            for (const [frame,scene,middle,half] of [["16:9",clock,.525,.345],["9:16",tall,.66,.21]]) {
                for (const [label,actual,ref] of [["Sun",scene,c.sun],["Moon",scene.moon,c.moon]]) {
                    const x=middle+side*half*Math.sin(ref[0]*rad)*Math.cos(ref[1]*rad)
                    near(actual.x,x,.001,name+" "+label+" "+frame+" x")
                    near(actual.y,.455-.35*Math.sin(ref[1]*rad),.0015,name+" "+label+" "+frame+" y")
                }
            }
            // Horizons sees the phase from the city, SunCalc from the centre of the Earth.
            // Lunar parallax is at most 1.03 degrees, which alone can change the lit
            // fraction by .9 points. The largest difference here is .85. The limit of 1.2
            // moves the terminator by half a pixel on the 41 pixel Moon at 1080p.
            near(clock.moon.fraction*100,c.illuminated,1.2,name+" phase")
            // The lit side is undefined close to a full or new Moon.
            // Parallax, refraction and the short SunCalc series differ from Horizons by up
            // to .64 degrees here. The limit of 1.5 moves the rim by half a pixel at 1080p.
            if (c.moon[1]>0 && c.illuminated>5 && c.illuminated<97)
                near(turn(clock.moon.tilt/rad,limb(c.sun,c.moon)),0,1.5,name+" lit side")
            // In these Sydney cases the lit side must face the Sun of the scene.
            if (c.city==="Sydney" && c.moon[1]>0 && c.sun[1]>-12 && c.illuminated>5 && c.illuminated<97) {
                ++facing
                if ((clock.x-clock.moon.x)*Math.cos(clock.moon.tilt)<=0)
                    throw new Error(name+": lit side faces away from the Sun")
            }
            if (c.sun[1]<-12) near(clock.light,0,0,name+" night")
            if (c.sun[1]>18) near(clock.day,1,0,name+" day")
        }
        if (!facing) throw new Error("no Moon next to the Sun in Sydney")
        return cases.length
    }
}
