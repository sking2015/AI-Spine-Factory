"""Blocking in illustration coordinates. Angles relative to the downward vertical."""
from math import cos, pi, radians, sin, hypot
from core import animation as a
from rig import SIDES, L1, L2, DEBRIS

FPS=30
DURATION={"idle":90,"walk":48,"attack":54,"hit":18,"death":54}
CONTACT=24

# X, drop, torso pitch, head compensation, jaw, near upper/fore/fist, far upper/fore/fist.
REST=(0,0,0,0,0, -44,9,5, 49,34,17)


def strike():
    # Put the lowest knuckle at y = 500. Shoulder is (-50, -127) about the waist.
    pitch=radians(-52)
    sx=53-50*cos(pitch)+127*sin(-pitch)
    sy=288+50*sin(pitch)-127*cos(pitch)
    x=sx+114*sin(radians(6))+96*sin(radians(17))
    # 70.5 includes the outer ink, measured at 50% coverage.
    drop=500-(sy+114*cos(radians(6))+96*cos(radians(17))+70.5)
    return (13,32,-52,36,-8, 6,17,0, 64,87,81),x,drop-32


HIT,POINT,COMPRESSION=strike()
KEYS={
    "attack":[
        (0,REST),
        (5,(-6,19,-6,4,-3, -54,25,12, 35,37,26)),
        (14,(-24,-9,13,-10,-15, -122,145,142, 58,74,60)),
        (18,(-27,-9,16,-9,-19, -131,157,171, 64,81,64)),
        (20,(-21,-10,13,-12,-19, -109,153,160, 66,84,69)),
        (22,(2,14,-16,8,-14, -31,111,108, 70,82,74)),
        (23,(10,25,-36,22,-12, 0,64,57, 64,82,73)),
        (24,HIT),
        (26,(14,33,-54,34,-3, 4,24,0, 66,87,82)),
        (30,(12,32,-52,35,-5, 7,19,0, 64,84,76)),
        (35,(11,28,-42,33,-3, 4,35,6, 59,76,63)),
        (44,(7,14,-6,9,-2, -37,33,26, 51,43,32)),
        (49,(-2,-3,2,-1,0, -47,7,2, 48,32,13)),
        (54,REST)],
    "hit":[
        (0,REST),
        (2,(-17,1,9,10,-8, -16,45,39, 59,55,41)),
        (4,(-31,7,16,14,-16, -10,59,48, 65,64,51)),
        (7,(-25,16,10,4,-10, -18,48,47, 57,54,52)),
        (12,(4,13,-5,-4,-1, -41,14,15, 38,31,24)),
        (18,REST)],
    "death":[
        (0,REST),
        (5,(-24,3,13,10,-16, -18,42,37, 59,57,45)),
        (10,(-27,22,8,4,-12, -43,26,28, 44,37,25)),
        (17,(-56,69,-7,-8,-8, -56,24,4, 39,47,32)),
        (20,(-62,78,-13,-3,-6, -49,24,7, 46,58,46)),
        (24,(-62,78,-32,12,-10, -46,36,15, 60,79,67)),
        (27,(-61,78,-48,31,-7, -45,45,32, 70,85,79)),
        (30,(-60,78,-60,54,0, -32,46,47, 69,88,87)),
        (33,(-61,76,-56,46,-3, -38,52,58, 76,90,88)),
        (39,(-60,78,-60,53,0, -31,46,52, 68,88,87)),
        (54,(-60,78,-60,53,0, -31,46,52, 68,88,87))]
}


def blocked(clip,f):
    keys=KEYS[clip]
    for (u,p),(v,q) in zip(keys,keys[1:]):
        if f<=v:
            t=(f-u)/(v-u)
            # Preserve momentum through the downswing.
            if clip=="attack" and 20<=u<24 or clip=="death" and 24<=u<30:
                return a.mix(p,q,t)
            return a.mix(p,q,t*t*(3-2*t))
    return keys[-1][1]


def foot(side,f):
    # Both toe and heel run at exactly -140 units/s through the support phase.
    u=(f+(24 if side=="f" else 0))%48
    if u<=27:
        off=63-u*140/FPS
        lift=roll=0
    else:
        t=(u-27)/21
        off=-63-49*t+175*t*t*(3-2*t)
        lift=37*sin(pi*t)**2
        roll=-17*sin(2*pi*t)*sin(pi*t)
    base=-29 if side=="n" else 32
    return base+off-SIDES[side][1][0],lift,roll,1,1


def pose(clip,f):
    p={}
    def turn(n,r):
        p[n]=(0,0,r,1,1)

    lag=tail=cloth=hem=0
    breath=0
    if clip=="idle":
        t=f*2*pi/90
        s=sin(t)
        breath=sin(t-.4)
        main=(1.8*s,-4.2*s,1.9*s,-2.6*sin(t-.49),-2-2*sin(t-1.4),
              -44-2.1*s,9+3*sin(t-.65),5+4*sin(t-1.07),
              49+2*s,34-3*sin(t-.45),17-3.8*sin(t-1.4))
        lag=1.6*sin(t-1.16)
        tail=3.4*sin(t-1.47)
        cloth=2*sin(t-1)
        hem=2.4*sin(t-1.6)
    elif clip=="walk":
        t=f*2*pi/48
        s=cos(t-.23)
        main=(4*sin(t*2-.3),5+7*cos(t*2-.82),-3.5-2.8*cos(t*2-.9)+2*s,
              3.3+2.4*cos(t*2-1.32),-3-2*sin(t*2-.8),
              -28-24*s,22-23*cos(t-.52),12-26*cos(t-.82),
              29+25*s,37+25*cos(t-.63),20+28*cos(t-.85))
        lag=3*sin(t*2-1)
        tail=5*sin(t*2-2)
        cloth=-7-10*cos(t-.61)
        hem=-6-11*cos(t-1.18)
        for side in SIDES:
            p["foot_"+side]=foot(side,f)
    else:
        main=blocked(clip,f)
        if clip=="attack":
            lag=5*a.pulse(f,19,7,4)-8*a.pulse(f,26,4,8)+4*a.pulse(f,43,8,8)
            tail=-9*a.pulse(f,17,8,7)+15*a.pulse(f,26,4,10)-9*a.pulse(f,44,8,8)
            cloth=11*a.pulse(f,16,12,6)-22*a.pulse(f,23,5,5)+22*a.pulse(f,30,6,12)
            hem=11*a.pulse(f,19,9,6)-14*a.pulse(f,25,4,5)+16*a.pulse(f,32,6,11)
        elif clip=="hit":
            lag=-7*a.pulse(f,5,5,8)
            tail=-13*a.pulse(f,6,5,6)+6*a.pulse(f,12,4,6)
            cloth=13*a.pulse(f,5,5,6)-9*a.pulse(f,12,5,6)
            hem=cloth*.8
        else:
            lag=6*a.pulse(f,9,7,9)-8*a.pulse(f,32,5,8)
            tail=6*a.pulse(f,23,6,4)-76*a.ease(f,25,30)
            cloth=11*a.pulse(f,9,9,6)+47*a.ease(f,12,28)
            hem=14*a.pulse(f,20,7,11)+17*a.ease(f,27,38)
            p["foot_f"]=(-24*a.ease(f,13,25),0,0,1,1)
    x,down,pitch,nod,jaw,*angles=main
    p["pelvis"]=(x,-down,0,1,1)
    load=a.gate(f,20,24,30,44) if clip=="attack" else 0
    cx,cy=40*load,COMPRESSION*load
    if clip=="attack" and CONTACT<=f<=35:
        # Lock the hand through the recoil by putting the weight over the contact.
        u,c=map(radians,angles[:2])
        r=radians(pitch)
        lock=1-a.ease(f,30,35)
        tx=POINT-(x-50*cos(r)-127*sin(r)+114*sin(u)+96*sin(c))
        ty=500-(288+down+50*sin(r)-127*cos(r)+114*cos(u)+96*cos(c)+70.5)
        cx+=lock*(tx-cx)
        cy+=lock*(ty-cy)
    p["chest"]=(cx,2*breath-cy,pitch,1,1)
    turn("ridge",lag)
    turn("head",nod)
    turn("jaw",jaw)
    turn("beard",tail)
    turn("cloth",cloth)
    turn("hem",hem)
    for i,(side,(hip,ankle,_,_,_,rest)) in enumerate(SIDES.items()):
        u,c,e=angles[i*3:i*3+3]
        k="_"+side
        turn("upper"+k,u-rest[0]-pitch)
        turn("fore"+k,c-u-rest[1]+rest[0])
        turn("fist"+k,e-c-rest[2]+rest[1])
        turn("pauldron"+k,(u-rest[0]-pitch)*.18+lag*.5)
        dx,dy,*_=p.get("foot"+k,(0,0))
        distance=hypot(ankle[0]+dx-hip[0]-x,ankle[1]-dy-hip[1]-down)
        if distance>L1+L2-.2:
            raise ValueError((clip,f,k,distance))
    if clip=="attack":
        # The impact anchor stays on the floor while fragments follow individual arcs.
        p["wave"]=(POINT,1,0,1,1)
        p["eruption"]=(0,0,0,.82+.32*a.ease(f,23,29),.45+.65*a.pulse(f,26,3,10))
        for j in range(DEBRIS):
            t=max(0,min(1,(f-CONTACT)/(9+j%4*2)))
            h=(65+23*(j%5))*4*t*(1-t)
            size=(.36+.13*(j%4))*(1-.85*t)
            p[f"chip_{j}"]=((-1)**j*(53+j*26)*t,h,(-1)**j*(j*21+t*245),size,size)
    return p


def animate(data):
    for name,n in DURATION.items():
        clip=a.add(data,name,a.sample(lambda t:pose(name,t*FPS),n,fps=FPS,
                                       loop=name in ("idle","walk"),tolerance=.035))
        if name=="death":
            for f,alpha in [(0,255),(10,255),(21,84),(25,151),(31,0)]:
                a.color(clip,"gaze",f/FPS,f"ffffff{alpha:02x}")
        if name!="attack":
            continue
        data["events"]["attack_hit"]={"int":1}
        a.event(clip,CONTACT/FPS,"attack_hit",int=1)
        def flash(slot,path,keys):
            a.attachment(clip,slot,0,None)
            # Float32(0.8) is slightly later than a double precision 24/30 seek.
            # Pre-roll attachment only by one 3.8 JSON precision unit.
            a.attachment(clip,slot,keys[0][0]/FPS-.00001,path)
            for f,alpha in keys:
                a.color(clip,slot,f/FPS,f"ffffff{alpha:02x}")
            a.attachment(clip,slot,keys[-1][0]/FPS,None)
        flash("aura","knuckle_light",[(7,0),(15,155),(19,245),(23,255),(26,175),(31,0)])
        flash("ice","frostwave",[(24,197),(26,255),(30,180),(36,0)])
        # Fade out each fragment before its trajectory ends.
        for j in range(DEBRIS):
            end=CONTACT+9+j%4*2
            flash(f"dust_{j}","splinter",[(24,255),(end-4,215),(end,0)])
    return data
