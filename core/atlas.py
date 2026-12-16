"""Spine 3.8 text atlases. Top-left pixel coordinates, straight alpha."""

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image


def pair(value):
    x, y = value.split(",")
    return int(x), int(y)


@dataclass
class Region:
    name: str
    fields: dict[str, str] = field(default_factory=dict)

    @property
    def rect(self):
        x, y = pair(self.fields["xy"])
        w, h = pair(self.fields["size"])
        angle = self.fields.get("rotate", "false").lower()
        if angle in ("true", "90", "270"):
            w, h = h, w
        elif angle not in ("false", "0", "180"):
            raise ValueError(f"Bad rotation: {angle}")
        return x, y, w, h

    def crop(self, image, restore=False):
        x, y, w, h = self.rect
        result = image.crop((x, y, x + w, y + h))
        turn = {"true": 90, "false": 0}.get(self.fields.get("rotate", "false").lower())
        if turn is None:
            turn = int(self.fields["rotate"])
        if turn:
            result = result.rotate(-turn, expand=True)
        if restore and "orig" in self.fields:
            ox, oy = pair(self.fields.get("offset", "0,0"))
            canvas = Image.new("RGBA", pair(self.fields["orig"]))
            canvas.paste(result, (ox, canvas.height - oy - result.height))
            return canvas
        return result

    def lines(self):
        return [self.name, *(f"  {k}: {v}" for k, v in self.fields.items())]


@dataclass
class Page:
    name: str
    fields: dict[str, str] = field(default_factory=dict)
    regions: list[Region] = field(default_factory=list)


def read(path):
    pages = []
    page = None
    for raw in Path(path).read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line:
            page = None
        elif page is None:
            page = Page(line)
            pages.append(page)
            current = page
        elif ":" in line:
            key, value = line.split(":", 1)
            if key.strip() in current.fields:
                raise ValueError(f"{current.name}: duplicate atlas field {key.strip()}")
            current.fields[key.strip()] = value.strip()
        else:
            current = Region(line)
            page.regions.append(current)
    if not pages:
        raise ValueError("Empty atlas")
    return pages


def write(path, pages, newline="\n"):
    lines = []
    for page in pages:
        lines.extend(["", page.name])
        lines.extend(f"{k}: {v}" for k, v in page.fields.items())
        for region in page.regions:
            lines.extend(region.lines())
    Path(path).write_bytes((newline.join(lines) + newline).encode("utf8"))


def layout(sizes, limit=(2048, 2048), margin=6):
    """Stable longest-side-first placement, with a margin on every edge."""
    if not sizes or margin < 0:
        raise ValueError("Expected nonempty parts and nonnegative margin")
    layout = {}
    free = [(0, 0, *limit)]
    for name, (w, h) in sorted(sizes.items(), key=lambda t: -max(t[1])):
        if min(w, h) <= 0:
            raise ValueError(f"Invalid size: {name}")
        W, H = w + 2 * margin, h + 2 * margin
        i = min(
            (i for i, (a, b, u, v) in enumerate(free) if u >= W and v >= H),
            key=lambda i: (free[i][1], free[i][0]),
            default=None,
        )
        if i is None:
            raise ValueError(f"No space for {name} within {limit}")
        a, b, u, v = free[i]
        layout[name] = (a + margin, b + margin, w, h)
        leftovers = []
        for left, t, u, v in free:
            r, d = left + u, t + v
            if left >= a + W or r <= a or t >= b + H or d <= b:
                leftovers.append((left, t, u, v))
                continue
            if left < a:
                leftovers.append((left, t, a - left, v))
            if t < b:
                leftovers.append((left, t, u, b - t))
            if r > a + W:
                leftovers.append((a + W, t, r - a - W, v))
            if d > b + H:
                leftovers.append((left, b + H, u, d - b - H))
        free = list(dict.fromkeys(leftovers))
    return layout


def region(name, rect):
    x, y, w, h = rect
    return Region(
        name,
        dict(
            rotate="false",
            xy=f"{x}, {y}",
            size=f"{w}, {h}",
            orig=f"{w}, {h}",
            offset="0, 0",
            index="-1",
        ),
    )


def pack(parts, page_name, limit=(2048, 2048), margin=6, extrusion=4, align=64):
    """Pack prepared PIL images and extrude their edges. Return (Page, image)."""
    if not 0 <= extrusion <= margin or align < 1:
        raise ValueError("Check extrusion, margin and alignment")
    boxes = layout({n: im.size for n, im in parts.items()}, limit, margin)
    used = max(y + h + margin for x, y, w, h in boxes.values())
    width, height = limit[0], min(limit[1], ((used + align - 1) // align) * align)
    atlas = Image.new("RGBA", (width, height))
    page = Page(
        page_name,
        dict(size=f"{width},{height}", format="RGBA8888", filter="Linear,Linear", repeat="none"),
    )
    for name, rect in boxes.items():
        x, y, w, h = rect
        page.regions.append(region(name, rect))
        arr = np.asarray(parts[name].convert("RGBA"))
        e = extrusion
        atlas.paste(Image.fromarray(np.pad(arr, ((e, e), (e, e), (0, 0)), mode="edge")), (x - e, y - e))
    return page, atlas


def append(source, dest, additions, gap=0):
    """Copy a single page, adding name -> (x,y,image) without repacking old regions."""
    source, dest = Path(source), Path(dest)
    (page,) = read(source)
    if Path(page.name).name != page.name or gap < 0:
        raise ValueError("Expected a sibling page file and nonnegative gap")
    if source.parent.resolve() == dest.parent.resolve():
        raise ValueError("Use a separate output directory to preserve the original")
    img = Image.open(source.parent / page.name).convert("RGBA")
    # Preserve the last existing line ending as well as all internal separators.
    original = source.read_bytes()
    if original[len(original.rstrip(b"\r\n")) :] not in (b"", b"\n", b"\r\n"):
        raise ValueError("Unexpected trailing page separator")
    raw = original if original.endswith(b"\n") else original + b"\n"
    for name, (x, y, patch) in additions.items():
        w, h = patch.size
        if x < 0 or y < 0 or min(w, h) <= 0 or x + w > img.width or y + h > img.height:
            raise ValueError(f"Outside page: {name}")
        for old in page.regions:
            a, b, u, v = old.rect
            if name == old.name or not (
                x >= a + u + gap or y >= b + v + gap or a >= x + w + gap or b >= y + h + gap
            ):
                raise ValueError(f"{name} conflicts with {old.name}")
        if img.crop((x, y, x + w, y + h)).getbbox() is not None:
            raise ValueError(f"Occupied pixels: {name}")
        reg = region(name, (x, y, w, h))
        page.regions.append(reg)
        img.paste(patch.convert("RGBA"), (x, y))
        raw += ("\n".join(reg.lines()) + "\n").encode("utf8")
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest.parent / page.name)
    dest.write_bytes(raw)
    return page
