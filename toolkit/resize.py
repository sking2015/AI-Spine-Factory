"""Resize Spine 3.8 JSON and straight-alpha PNG atlas pages."""

import argparse
import json
import math
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from core import atlas, drawing, spine, validation
from core.validation import require
from toolkit.inspect import inspect, summary


def _geometry(data, factor):
    def fields(obj, *keys):
        for key in keys:
            if key in obj:
                require(validation.number(obj[key]), f"Invalid distance {key}")
                if factor != 1:
                    obj[key] *= factor

    for key, value in data.items():
        if key in ("ik", "transform", "path"):
            continue
        if (
            key in ("physics", "constraints", "paths")
            or (key.lower().endswith(("constraint", "constraints")) and isinstance(value, (dict, list)))
            or (
                isinstance(value, list)
                and any(isinstance(c, dict) and "target" in c and "bones" in c for c in value)
            )
        ):
            raise ValueError(f"Unsupported constraint: {key}")
    fields(data["skeleton"], "x", "y", "width", "height")
    for bone in data["bones"]:
        fields(bone, "x", "y", "length")
    for c in data.get("ik", []):
        fields(c, "softness")
    for c in data.get("transform", []):
        fields(c, "x", "y")
    distances = {}
    for c in data.get("path", []):
        pos, space = c.get("positionMode", "percent"), c.get("spacingMode", "length")
        require(
            pos in ("fixed", "percent") and space in ("length", "fixed", "percent"),
            f"Unsupported path modes {pos}/{space}",
        )
        keys = [
            k
            for k, absolute in (("position", pos == "fixed"), ("spacing", space != "percent"))
            if absolute
        ]
        fields(c, *keys)
        distances[c["name"]] = keys

    for skin in data.get("skins", []):
        for items in skin.get("attachments", {}).values():
            for name, a in items.items():
                kind = a.get("type", "region")
                require(
                    kind
                    in ("region", "mesh", "linkedmesh", "path", "boundingbox", "clipping", "point"),
                    f"{name}: unsupported attachment {kind}",
                )
                if kind in ("region", "point"):
                    fields(a, "x", "y")
                if kind in ("region", "mesh", "linkedmesh"):
                    if factor != 1:
                        for k in ("width", "height"):
                            a.setdefault(k, 32)
                    fields(a, "width", "height")
                if kind in ("region", "point"):
                    continue
                if kind == "linkedmesh" or (kind == "mesh" and "parent" in a):
                    require("parent" in a, f"{name}: missing linked mesh parent")
                    continue
                v = a["vertices"]
                if kind == "mesh":
                    weighted = len(v) != len(a["uvs"])
                else:
                    weighted, _ = validation.vertex_stats(v, a["vertexCount"], len(data["bones"]), name)
                    if kind == "path" and factor != 1:
                        a["lengths"] = [x * factor for x in a["lengths"]]
                if factor == 1:
                    continue
                if not weighted:
                    a["vertices"] = [x * factor for x in v]
                else:
                    # mesh_stats has already checked counts, indices and weights.
                    i = 0
                    while i < len(v):
                        count = v[i]
                        i += 1
                        for _ in range(count):
                            v[i + 1] *= factor
                            v[i + 2] *= factor
                            i += 4

    for anim in data.get("animations", {}).values():
        for key in anim:
            if key == "physics" or key.lower().endswith(("constraint", "constraints")):
                raise ValueError(f"Unsupported constraint timeline: {key}")
        require(not ("paths" in anim and "path" in anim), "Ambiguous path timelines")
        for tracks in anim.get("bones", {}).values():
            for frame in tracks.get("translate", []):
                fields(frame, "x", "y")
        for frames in anim.get("ik", {}).values():
            for frame in frames:
                fields(frame, "softness")
        for name, tracks in anim.get("paths", anim.get("path", {})).items():
            for key in distances[name]:
                for frame in tracks.get(key, []):
                    fields(frame, key)
        for slots in anim.get("deform", {}).values():
            for attachments in slots.values():
                for frames in attachments.values():
                    for frame in frames:
                        if "vertices" in frame and factor != 1:
                            frame["vertices"] = [x * factor for x in frame["vertices"]]


def _round(n):
    return math.floor(n + 0.5)


def _pair(a, b):
    return f"{a}, {b}"


def _tiles(page, source, scale):
    require(Path(page.name).suffix.lower() == ".png" and page.regions, f"Unsupported page: {page.name}")
    keys = list(page.fields)
    if keys[:1] == ["size"]:
        keys = keys[1:]
    require(
        keys == ["format", "filter", "repeat"]
        and page.fields["format"] == "RGBA8888"
        and page.fields["repeat"] == "none"
        and all(f.strip() in ("Linear", "Nearest") for f in page.fields["filter"].split(","))
        and page.fields["filter"].count(",") == 1,
        f"Unsupported atlas page fields: {page.fields}",
    )
    with Image.open(source) as im:
        require(im.format == "PNG", f"Expected PNG: {page.name}")
        image = im.convert("RGBA")
    tiles = []
    for r in page.regions:
        f = r.fields
        require(
            list(f) == ["rotate", "xy", "size", "orig", "offset", "index"]
            and f["rotate"] in ("true", "false", "0", "90"),
            f"Unsupported atlas region: {r.name} {f}",
        )
        int(f["index"])
        size = atlas.pair(f["size"])
        orig = atlas.pair(f["orig"])
        offset = atlas.pair(f["offset"])
        require(
            all(0 <= o and o + s <= d for o, s, d in zip(offset, size, orig)), f"Invalid trim: {r.name}"
        )
        # A fractional trim changes the normalized visible bounds. Restore the
        # canvas before filtering in that case to keep the attachment pivot.
        restore = any(
            s != d and any(not float(v * scale).is_integer() for v in (s, d, o))
            for s, d, o in zip(size, orig, offset)
        )
        tile = r.crop(image, restore=restore)
        dims = tuple(max(1, _round(d * scale)) for d in tile.size)
        tiles.append((tile, dims))
        if scale == 1:
            continue
        f["size"] = _pair(*dims)
        f["orig"] = _pair(*(max(1, _round(d * scale)) for d in orig))
        f["offset"] = "0, 0" if restore else _pair(*(_round(o * scale) for o in offset))
    return image.size, tiles


def _pack(page, dest, size, scale, tiles, *, repack=False, max_page_pixels=None):
    width, height = [max(1, _round(d * scale)) for d in size]
    boxes = {}
    parts = {}
    fits = not repack
    for i, (r, tile) in enumerate(zip(page.regions, tiles, strict=True)):
        f = r.fields
        x, y = atlas.pair(f["xy"])
        if f["rotate"] in ("true", "90"):
            tile = tile.transpose(Image.Transpose.ROTATE_90)
        parts[i] = tile
        u, v = _round(x * scale), _round(y * scale)
        w, h = tile.size
        if fits and (
            u < 1
            or v < 1
            or u + w >= width
            or v + h >= height
            or any(
                u + w + 2 > left and left + bw + 2 > u and v + h + 2 > top and top + bh + 2 > v
                for left, top, bw, bh in boxes.values()
            )
        ):
            fits = False
        boxes[i] = (u, v, w, h)
    if not fits:
        width = max(width, max(t.width + 2 for t in parts.values()))
        boxes = atlas.layout(
            {i: t.size for i, t in parts.items()},
            (width, sum(t.height + 2 for t in parts.values())),
            margin=1,
        )
        used = max(y + h + 1 for x, y, w, h in boxes.values())
        if repack:
            width = max(x + w + 1 for x, y, w, h in boxes.values())
            height = used
        else:
            height = max(height, used)
    page.fields = {
        "size": _pair(width, height),
        **{k: v for k, v in page.fields.items() if k != "size"},
    }
    if max_page_pixels is not None:
        require(width * height <= max_page_pixels, f"{page.name}: repacked page exceeds pixel limit")
    result = Image.new("RGBA", (width, height))
    for i, (x, y, w, h) in boxes.items():
        page.regions[i].fields["xy"] = _pair(x, y)
        padded = np.pad(np.asarray(parts[i]), ((1, 1), (1, 1), (0, 0)), mode="edge")
        result.paste(Image.fromarray(padded), (x - 1, y - 1))
    result.save(dest)


def resize(json_path, scale, mode, output, *, filter="lanczos", atlas_path=None, max_page_pixels=None):
    """Write a new validated bundle and return JSON-compatible before/after reports."""
    require(validation.number(scale) and scale > 0, "Scale must be finite and positive")
    require(mode in ("asset", "texture") and filter in ("lanczos", "nearest"), "Unknown mode or filter")

    def render(pages, folder, stage):
        for page in pages:
            source, dest = folder / page.name, stage / page.name
            size, tiles = _tiles(page, source, scale)
            if scale == 1:
                shutil.copyfile(source, dest)
                continue
            parts = []
            for tile, dims in tiles:
                if filter == "nearest":
                    tile = tile.resize(dims, Image.Resampling.NEAREST)
                parts.append(drawing.prepare(tile, dims))
            _pack(page, dest, size, scale, parts, max_page_pixels=max_page_pixels)

    return _convert(
        json_path,
        atlas_path,
        output,
        render,
        factor=scale if mode == "asset" else 1,
        copy_atlas=scale == 1,
    )


def _convert(json_path, atlas_path, output, render, *, factor=1, copy_atlas=False):
    """Validate, stage a complete bundle, then publish without replacing files."""
    path = Path(json_path)
    require(path.suffix.lower() == ".json", "Expected a Spine 3.8 JSON file")
    sheet = Path(atlas_path) if atlas_path else path.with_suffix(".atlas")
    out = Path(output).resolve()
    pages = atlas.read(sheet)
    require(
        all("xy" in r.fields and "size" in r.fields for p in pages for r in p.regions),
        "Unsupported atlas format, expected Spine 3.8 xy and size",
    )
    before = inspect(path, sheet)
    data = spine.load(path)
    _geometry(data, factor)
    files = {Path(path.name): path, Path(path.stem + ".atlas"): sheet}
    for p in pages:
        rel = Path(p.name)
        require(
            not rel.anchor and ".." not in rel.parts and rel not in files,
            f"Unsafe or duplicate page {rel}",
        )
        files[rel] = sheet.parent / rel
    for rel in files:
        target = out / rel
        require(
            target.resolve() == target and not target.exists() and not target.is_symlink(),
            f"Refusing to overwrite or redirect {target}",
        )
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp)
        for p in pages:
            dest = stage / p.name
            dest.parent.mkdir(parents=True, exist_ok=True)
        render(pages, sheet.parent, stage)
        if factor == 1:
            shutil.copyfile(path, stage / path.name)
        else:
            spine.save(stage / path.name, data)
        if copy_atlas:
            shutil.copyfile(sheet, stage / (path.stem + ".atlas"))
        else:
            atlas.write(stage / (path.stem + ".atlas"), pages)
        after = inspect(stage / path.name)
        for rel in files:
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            with (stage / rel).open("rb") as src, (out / rel).open("xb") as dst:
                shutil.copyfileobj(src, dst)
    return dict(before=before, after=after)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("--scale", required=True, type=float)
    parser.add_argument("--mode", required=True, choices=("asset", "texture"))
    parser.add_argument("--output", required=True)
    parser.add_argument("--filter", default="lanczos", choices=("lanczos", "nearest"))
    parser.add_argument("--atlas")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = resize(
            args.source, args.scale, args.mode, args.output, filter=args.filter, atlas_path=args.atlas
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError) as e:
        parser.exit(1, f"Resize failed: {e}\n")
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for key, report in result.items():
            print(key, summary(report))


if __name__ == "__main__":
    main()
