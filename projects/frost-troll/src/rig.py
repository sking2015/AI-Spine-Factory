"""Spine 3.8 setup. Body anchors in illustration space, bone coordinates Y up."""
from math import acos, atan2, degrees, hypot
from core import rigging, spine
from bust import CHEST, HEAD, JAW

HIP = (0,296)
L1,L2 = 103,98
# Side -> hip anchor, ankle, shoulder, upper / lower arm lengths and downward-axis rotations.
SIDES = {
    "n": ((-30,302),(-76,472),(-50,161),114,96,(-44,9,5)),
    "f": ((31,298),(95,466),(97,167),116,94,(49,34,17)),
}
FAR = "a1afceff"
DEEP = "8898bdff"
DEBRIS=8


def build(rects):
    data=spine.new(x=-224,y=0,width=531,height=500,fps=30,images="./")
    rig=rigging.Rig(data,rects)
    b=rig.bone
    b("root")
    b("pelvis","root",HIP[0],500-HIP[1])

    def anchor(name,parent,at,origin):
        b(name,parent,at[0]-origin[0],origin[1]-at[1])

    anchor("chest","pelvis",CHEST,HIP)
    anchor("ridge","chest",(-38,118),CHEST)
    anchor("head","chest",HEAD,CHEST)
    anchor("jaw","head",JAW,HEAD)
    anchor("beard","jaw",(173,223),JAW)
    b("cloth","pelvis",33,-2)
    b("hem","cloth",0,-54)
    for side,(hip,ankle,shoulder,u,v,(a,c,e)) in SIDES.items():
        k="_"+side
        b("foot"+k,"root",ankle[0],500-ankle[1])
        dx,dy=ankle[0]-hip[0],hip[1]-ankle[1]
        length=hypot(dx,dy)
        angle=degrees(atan2(dy,dx)+acos((L1**2+length**2-L2**2)/(2*L1*length)))
        knee=degrees(acos((length**2-L1**2-L2**2)/(2*L1*L2)))
        b("thigh"+k,"pelvis",hip[0],HIP[1]-hip[1],angle,L1)
        b("shin"+k,"thigh"+k,L1,0,-knee,L2)
        rig.ik("plant"+k,["thigh"+k,"shin"+k],"foot"+k,bend=False)
        b("upper"+k,"chest",shoulder[0],CHEST[1]-shoulder[1],a-90,u)
        b("fore"+k,"upper"+k,u,0,c-a,v)
        b("fist"+k,"fore"+k,v,0,e-c+90)
        anchor("pauldron"+k,"chest",shoulder,CHEST)
    b("wave","root",0,0)
    b("eruption","wave")
    for j in range(DEBRIS):
        b(f"chip_{j}","wave")
    r=rig.region
    for side in ("f","n"):
        k="_"+side
        tone=DEEP if side=="f" else None
        if side=="n":
            r("haunch","pelvis")
        r("foot"+k,"foot"+k,"foot",col=tone)
        r("thigh"+k,"thigh"+k,"thigh",angle=90,col=tone)
        r("calf"+k,"shin"+k,"calf",angle=90,col=tone)

    def arm(k,scale,tone):
        r("deltoid"+k,"upper"+k,"deltoid",angle=90,scale=scale,sy=1,col=tone)
        r("mantle"+k,"pauldron"+k,"mantle",scale=scale if k=="_n" else .72,col=tone)
        r("forearm"+k,"fore"+k,"forearm",angle=90,scale=scale,sy=1,col=tone)
        r("fist"+k,"fist"+k,"fist",scale=scale,col=tone)

    arm("_f",.92,FAR)
    r("ridge","ridge")
    r("body","chest")
    r("pelt","pelvis")
    world=rigging.world_matrices(data["bones"])

    def weights(x,y):
        location=rigging.to_world(world["cloth"],x,y)
        return [(name,*rigging.to_local(world[name],*location),w)
                for name,w in rigging.blend((-y-22)/67,["cloth","hem"])]

    rig.mesh("tabard","cloth","tabard",6,10,fn=weights)
    r("girdle","pelvis")
    r("head","head")
    r("gaze","head")
    r("jaw","jaw","chin")
    r("beard","beard","whiskers")
    arm("_n",1,None)
    r("aura","fist_n","knuckle_light",offset=(3,-28),visible=False)
    r("ice","eruption","frostwave",visible=False)
    for j in range(DEBRIS):
        r(f"dust_{j}",f"chip_{j}","splinter",visible=False)
    return data
