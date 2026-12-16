"""SVG in local, Y-down coordinates. Rasterization is an explicit step."""

import json
import os
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def paint(c):
    if c == "none":
        return c
    if c.startswith("@"):
        return "url(#" + c[1:] + ")"
    return "#" + c


class Drawing:
    """One batch of named parts. Colors use hex, 'none' or '@gradient'."""

    def __init__(self, scale=4):
        self.scale = scale
        self.rects = {}
        self.sources = {}
        self.buf = []

    def start(self, name, x, y, w, h):
        if self.buf or name in self.rects or not name or w <= 0 or h <= 0:
            raise ValueError(f"Invalid or unfinished part: {name}")
        self.name = name
        self.rects[name] = (x, y, w, h)
        self.buf = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" width="{w * self.scale}" height="{h * self.scale}" stroke-linecap="round" stroke-linejoin="round">'
        ]

    def p(self, d, c, s=None, w=2, a=1):
        self.buf.append(
            f'<path d="{d}" fill="{paint(c)}" opacity="{a}" stroke="{paint(s or "none")}" stroke-width="{w}"/>'
        )

    def line(self, d, c, w=2, a=1):
        self.p(d, "none", c, w, a)

    def dot(self, x, y, r, c, ry=None, a=1):
        self.buf.append(
            f'<ellipse cx="{x}" cy="{y}" rx="{r}" ry="{ry or r}" fill="{paint(c)}" opacity="{a}"/>'
        )

    def group(self, t):
        self.buf.append(f'<g transform="{t}">')

    def end(self):
        self.buf.append("</g>")

    def grad(self, n, colors, x=0, y=1):
        tag = "radialGradient" if not x and not y else "linearGradient"
        attrs = "" if tag == "radialGradient" else f'x2="{x}" y2="{y}"'
        colors = colors.split()
        if len(colors) < 2:
            raise ValueError("A gradient requires at least two stops")
        self.buf.append(f'<{tag} id="{n}" {attrs}>')
        for i, c in enumerate(colors):
            self.buf.append(
                f'<stop offset="{i / (len(colors) - 1)}" stop-color="#{c[:6]}" stop-opacity="{int(c[6:] or "ff", 16) / 255}"/>'
            )
        self.buf.append(f"</{tag}>")

    def finish(self):
        if not self.buf:
            raise ValueError("Call start first")
        self.sources[self.name] = "".join(self.buf) + "</svg>"
        self.buf.clear()

    def rasterize(self, folder):
        if self.buf:
            raise ValueError("Unfinished SVG")
        return rasterize(self.sources, folder)


def rasterize(sources, folder):
    """Render a name -> SVG text mapping to transparent PNGs via local Chrome."""
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    for name, source in sources.items():
        if not name or "/" in name or "\\" in name or ":" in name:
            raise ValueError(f"Expected a file stem: {name}")
        (folder / f"{name}.svg").write_text(source, encoding="utf8")
    script = Path(__file__).with_name("browser.mjs")
    subprocess.run(
        [os.getenv("NODE", "node"), script, "raster"],
        cwd=folder,
        input=json.dumps(list(sources)),
        text=True,
        check=True,
    )
    return {n: Image.open(folder / f"{n}.png").convert("RGBA") for n in sources}


def prepare(image, size, bleed=4, clockwise=False):
    """Downsample and extend RGB into transparent pixels without changing alpha."""
    if clockwise:
        image = image.transpose(Image.Transpose.ROTATE_270)
    img = image.convert("RGBA").resize(size, Image.Resampling.LANCZOS)
    arr = np.array(img)
    a = arr[:, :, 3]
    rgb = arr[:, :, :3].copy()
    for _ in range(bleed):
        rgb = np.where((a == 0)[:, :, None], cv2.dilate(rgb, np.ones((3, 3), np.uint8)), rgb)
    arr[:, :, :3] = rgb
    return Image.fromarray(arr)
