"""Inspect a validated Spine 3.8 JSON, atlas and PNG pages."""

import argparse
import json
from pathlib import Path

from PIL import Image

from core import atlas, spine, validation


def _area(regions):
    # Union of packed rectangles, counting atlas aliases only once.
    events = []
    for i, region in enumerate(regions):
        x, y, w, h = region.rect
        events.extend([(x, i, y, y + h), (x + w, i, y, y)])
    active = {}
    area = last = 0
    for x, i, y, bottom in sorted(events):
        if x != last:
            end = 0
            for a, b in sorted(active.values()):
                area += (x - last) * max(0, b - max(a, end))
                end = max(end, b)
        last = x
        if bottom == y:
            del active[i]
        else:
            active[i] = (y, bottom)
    return area


def _duration(anim):
    def times(node):
        if isinstance(node, list):
            if node:
                yield node[-1].get("time", 0)
        elif isinstance(node, dict):
            for child in node.values():
                yield from times(child)

    groups = (
        "bones",
        "slots",
        "ik",
        "transform",
        "paths",
        "path",
        "deform",
        "drawOrder",
        "draworder",
        "events",
    )
    return max((t for k in groups for t in times(anim.get(k))), default=0)


def inspect(json_path, atlas_path=None):
    """Return validated counts, timeline details and physical file and page statistics."""
    path = Path(json_path)
    sheet = Path(atlas_path) if atlas_path else path.with_suffix(".atlas")
    data = spine.load(path)
    stats = validation.validate(data, sheet)
    meta = data["skeleton"]
    details = {}
    for name, anim in data.get("animations", {}).items():
        events = [dict(name=e["name"], time=e.get("time", 0)) for e in anim.get("events", [])]
        details[name] = dict(duration=_duration(anim), events=events)
    pages = []
    files = {}
    pixels = used = 0
    for page in atlas.read(sheet):
        file = sheet.parent / page.name
        with Image.open(file) as im:
            w, h = im.size
        files[file.resolve()] = file.stat().st_size
        area = _area(page.regions)
        pixels += w * h
        used += area
        pages.append(
            dict(
                name=page.name,
                width=w,
                height=h,
                regions=len(page.regions),
                bytes=files[file.resolve()],
                utilization=area / (w * h),
            )
        )
    sizes = dict(json=path.stat().st_size, atlas=sheet.stat().st_size, png=sum(files.values()))
    sizes["total"] = sum(sizes.values())
    linked = sum(
        "parent" in a and a.get("type") in ("mesh", "linkedmesh")
        for skin in data.get("skins", [])
        for items in skin.get("attachments", {}).values()
        for a in items.values()
    )
    stats["linkedMeshes"] = linked
    stats["meshes"] += linked
    return dict(
        version=meta["spine"],
        bounds={k: meta.get(k, 0) for k in ("x", "y", "width", "height")},
        counts=stats,
        animations=details,
        textures=pages,
        bytes=sizes,
        rgba8888Bytes=pixels * 4,
        utilization=used / pixels,
    )


def summary(report):
    b = report["bounds"]
    sizes = report["bytes"]
    pages = ", ".join(f"{p['name']} {p['width']}x{p['height']}" for p in report["textures"])
    return (
        f"Spine {report['version']}  {b['width']}x{b['height']}  {pages}  "
        f"used {report['utilization']:.1%}  RGBA {report['rgba8888Bytes']} B\n"
        f"JSON {sizes['json']} + atlas {sizes['atlas']} + PNG {sizes['png']} = {sizes['total']} B"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("--atlas")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        report = inspect(args.source, args.atlas)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
        parser.exit(1, f"Invalid asset: {e}\n")
    if args.json:
        print(json.dumps(report, indent=2))
        return
    print(summary(report))
    print("  ".join(f"{k} {v}" for k, v in report["counts"].items()))
    for name, clip in report["animations"].items():
        print(name, f"{clip['duration']}s", *(f"{e['name']}@{e['time']}" for e in clip["events"]))


if __name__ == "__main__":
    main()
