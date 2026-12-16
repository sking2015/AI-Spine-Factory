"""Local vector palette and motifs. All paths in scene units, y down."""
from math import atan2, degrees, hypot
from core.drawing import Drawing

INK = "0a1021"
FROST = "bdffff"
DARK = "18213b"


class Plate(Drawing):
    def part(self, name, box, pivot=(0, 0)):
        x, y = pivot
        left, top, w, h = box
        self.start(name, left - x, top - y, w, h)
        for key, stops in {
            "hide": "95c6d7 547c99 2b435f 1c233c",
            "steel": "b8e4ec 6883a1 374463 1b203b",
            "blue": "6389a6 324862 1c233c",
            "fur": "daffff 99c7d9 567595 334461",
            "snow": "f3ffff b4dfe9 6b9db8",
            "bone": "fff6d6 dec395 986659 512e40",
            "horn": "9db7c6 5b647f 292e4b 13182e",
            "lip": "30172e 872e47 cb5361",
            "cloth": "622640 3d1a32 210f27",
            "red": "bb5351 782d42 4e1d37",
            "gold": "ffe4a2 e69a50 b35632 522739",
            "iron": "50647b 30354e 1f2035 0e1326",
            "leather": "73413d 4e2d35 2c1c2d",
            "glass": "f4ffff 64faff 2298d8 344297 202050",
            "azure": "46edfa 238abe 234383 182054",
            "white": "ffffff afffff 43e7ff00",
            "crack": "e2ffff 70ffff 279beb",
        }.items():
            self.grad(key, stops)
        self.grad("light", "a0ffff89 15d4ff55 00baff00", 0, 0)
        self.grad("fire", "ffffff fff683 fc6442")
        self.grad("flare", "ffed9bfa ff653f92 ff2b0500", 0, 0)
        self.grad("gem", "fcffff 5bffff 148ada 144083", .7, 1)
        self.grad("edge", "b6faff 739bb9 2b3c5a", .9, .6)
        self.group(f"translate({-x},{-y})")
        return self.p, self.line, self.dot

    def done(self):
        self.end()
        self.finish()

    def shard(self, x, y, tx, ty, r, mirror=1):
        # An asymmetrical hexagonal prism with a fractured cap and internal reflections.
        angle = degrees(atan2(ty-y, tx-x))+90
        h = hypot(tx-x,ty-y)
        self.group(f"translate({x} {y}) rotate({angle}) scale({r/20*mirror} {h/100})")
        p, l = self.p, self.line
        p("M-16 3L-21 -67 -7 -100 14 -81 21 -7 3 6Z", "@azure", INK, 4.2)
        p("M-16 2L-21 -67 -7 -100 14 -81 21 -7 2 3Z", "@glass")
        p("M-21 -67L-7 -100 1 -74 -1 -14 -7 -31 -13 -18Z","@azure")
        p("M-7 -100L14 -81 1 -74Z","efffff")
        p("M-7 -100L-13 -71 -21 -67Z","92fbff")
        p("M1 -74L14 -81 21 -7 10 -23 7 -54 1 -25Z","@gem")
        p("M-15 -12L-9 -48 -4 -39 0 -58 0 -3Z","4bcffa",a=.49)
        p("M7 -55L13 -70 16 -44 12 -48 5 -30Z","ffffff",a=.34)
        p("M-20 -66L-7 -100 -16 -66 -16 -31Z M-7 -100L1 -74 2 -39 -1 -74Z M14 -81L17 -34 11 -78 0 -73Z","@white")
        l("M-15 -21L-9 -38 -3 -41 1 -51 5 -54","98ffff",.95,.84)
        l("M-20 -67L1 -74 14 -81","ddffff",1.4)
        self.end()

    def star(self, x, y, r):
        self.dot(x,y,r*2.3,"@light")
        self.group(f"translate({x} {y}) scale({r/10})")
        self.p("M0 -12L1.4 -1.6 8 0 1 1.4 0 11 -1 1 -8 0 -1.2 -1.4Z","ffffff")
        self.end()

    def stud(self,x,y,r=4):
        self.dot(x,y,r+1.7,INK)
        self.dot(x,y,r,"@gold")
        self.dot(x-.22*r,y-.4*r,.48*r,"fff2ae",.27*r)

    def seal(self,x,y,s=1,angle=0):
        self.group(f"translate({x} {y}) rotate({angle}) scale({s})")
        p = self.p
        p("M-23 0L0 -25 23 0 0 26Z", "@gold", INK,3)
        p("M-22 0L0 -24 -2 -14Z M0 22L19 0 11 2Z","ffdf8a")
        p("M-15 0L0 -17 15 0 0 18Z","222640",INK,2)
        p("M-10 0L0 -13 10 0 0 14Z","@gem")
        p("M-10 0L0 -13 -2 0 0 13Z","d0ffff")
        p("M10 0L-2 0 0 14Z","1776b1")
        self.star(-1,-9,4)
        self.end()

    def scars(self,x,y,s=1,angle=0):
        self.group(f"translate({x} {y}) rotate({angle}) scale({s})")
        for j in range(3):
            self.group(f"translate({j*6} {j*3}) scale({1-j*.16})")
            self.p("M-2 21L4 1 8 -3 14 -15 9 1 6 3Z","a4d9e6",a=.8)
            self.p("M-3 21L2 0 6 -4 14 -15 8 -2 5 1Z","25304d")
            self.end()
        self.end()
