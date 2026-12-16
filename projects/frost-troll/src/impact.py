"""Ground-locked ice burst and shards pivoted at the striking knuckles."""
from paint import FROST


def impact(d):
    p,l,dot=d.part("frostwave",(-210,-139,433,187))
    dot(0,-13,193,"@light",38)
    dot(0,-23,121,"@light",64)
    p("M-198 2L-96 -6 -131 -9 -49 -11 40 -10 184 -5 140 -2 212 0 88 6 129 9 17 11 -78 8 -29 5Z","54deff",a=.8)
    p("M-166 2L-44 -3 -80 -9 142 -4 101 0 177 0 37 5 -58 2Z","ffffff")
    for x,y,tx,ty,w in [(10,-3,126,-126,22),(43,-4,191,-71,16),(-18,0,-145,-68,14),
                        (70,-6,143,-56,12),(-56,0,-94,-75,12),(45,2,76,-83,13),
                        (107,-1,180,-21,8),(-63,1,-115,-38,10)]:
        d.shard(x,y,tx,ty,w)
    p("M-161 -38L-68 -12 -88 -32 -32 -11 -72 -77 1 -24 54 -61 31 -17 139 -68 73 -15 172 -27 91 -2 26 5 -52 3Z","@white")
    d.star(73,-38,15)
    d.star(-84,-17,11)
    d.done()
    p,l,dot=d.part("splinter",(-16,-20,36,43))
    p("M-11 2L-1 -17 14 -9 6 17Z","@gem","254787",1.2)
    p("M-11 2L-1 -17 -2 0 6 17Z","bdffff")
    p("M-1 -17L14 -9 -2 0Z","ffffff")
    d.done()
    p,l,dot=d.part("knuckle_light",(-103,-98,206,196))
    dot(0,0,96,"@light")
    dot(0,0,67,"@light")
    for x,y,r in [(-39,1,9),(29,-27,7),(-12,35,8),(45,17,13),(-52,-26,4)]:
        d.star(x,y,r)
    d.done()
