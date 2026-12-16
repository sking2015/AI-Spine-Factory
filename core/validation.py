"""Structural and reference checks for Spine 3.8 assets. Fail at the first error."""

import math
from pathlib import Path

from PIL import Image

from . import atlas, spine


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def names(items, section):
    result = {}
    for item in items:
        n = item["name"]
        require(isinstance(n, str) and n and n not in result, f"{section}: bad or duplicate name {n!r}")
        result[n] = item
    return result


def textures(path):
    pages = atlas.read(path)
    regions = set()
    for page in pages:
        parent = Path(path).resolve().parent
        file = (parent / page.name).resolve()
        require(
            file.is_relative_to(parent) and file.is_file(), f"Missing or external texture: {page.name}"
        )
        with Image.open(file) as image:
            image.load()
            if "size" in page.fields:
                require(
                    atlas.pair(page.fields["size"]) == image.size, f"{page.name}: incorrect page size"
                )
            for region in page.regions:
                x, y, w, h = region.rect
                require(
                    min(x, y) >= 0 and min(w, h) > 0 and x + w <= image.width and y + h <= image.height,
                    f"{page.name}/{region.name}: outside page",
                )
                regions.add(region.name)
    return pages, regions


def mesh_stats(mesh, bone_count, label="mesh"):
    uv = mesh["uvs"]
    count = len(uv) // 2
    require(count >= 3 and len(uv) % 2 == 0 and all(number(u) for u in uv), f"{label}: invalid UVs")
    triangles = mesh["triangles"]
    require(
        triangles
        and len(triangles) % 3 == 0
        and all(type(i) is int and 0 <= i < count for i in triangles),
        f"{label}: triangle index",
    )
    hull = mesh.get("hull", 0)
    require(type(hull) is int and 0 <= hull <= count, f"{label}: hull")
    weighted, multiple = vertex_stats(mesh["vertices"], count, bone_count, label)
    return dict(
        meshes=1,
        weightedMeshes=int(weighted),
        vertices=count,
        triangles=len(triangles) // 3,
        multiWeightedVertices=multiple,
    )


def vertex_stats(vertices, count, bone_count, label):
    require(type(count) is int and count > 0, f"{label}: invalid vertex count")
    require(all(number(v) for v in vertices), f"{label}: invalid vertex")
    weighted = len(vertices) != 2 * count
    multiple = 0
    if weighted:
        cursor = 0
        for i in range(count):
            msg = f"{label}: weighted vertex {i}"
            require(cursor < len(vertices), msg + " missing")
            n = vertices[cursor]
            cursor += 1
            require(
                type(n) is int and n >= 1 and cursor + 4 * n <= len(vertices), msg + " influence count"
            )
            total = 0
            for _ in range(n):
                b, x, y, w = vertices[cursor : cursor + 4]
                require(type(b) is int and 0 <= b < bone_count, msg + " bone index")
                require(0 <= w <= 1, msg + " weight range")
                total += w
                cursor += 4
            require(abs(total - 1) < 0.00002, msg + " weight sum")
            multiple += n > 1
        require(cursor == len(vertices), f"{label}: extra weighted vertex data")
    return weighted, multiple


def timed(keys, label):
    require(isinstance(keys, list) and keys, f"{label}: expected nonempty key list")
    last = 0
    for frame in keys:
        time = frame.get("time", 0)
        require(number(time) and time >= last, f"{label}: invalid key time")
        last = time
    return keys


def check_animation(name, anim, refs, attachments, skins, events):
    for group, allowed in refs.items():
        for target, tracks in anim.get(group, {}).items():
            label = f"{name}/{group}/{target}"
            require(target in allowed, f"{label}: unknown target")
            if group in ("ik", "transform"):
                timed(tracks, label)
                continue
            for channel, keys in tracks.items():
                for frame in timed(keys, f"{label}/{channel}"):
                    if group == "slots" and channel == "attachment":
                        path = frame.get("name")
                        require(
                            path is None or (target, path) in attachments,
                            f"{label}: unknown attachment {path}",
                        )
                    elif group == "bones" and channel in ("rotate", "translate", "scale", "shear"):
                        for field in ("angle",) if channel == "rotate" else ("x", "y"):
                            require(number(frame.get(field, 0)), f"{label}/{channel}: invalid {field}")
    for skin, slot_map in anim.get("deform", {}).items():
        require(skin in skins, f"{name}: unknown deform skin {skin}")
        for slot, tracks in slot_map.items():
            for path, keys in tracks.items():
                require(
                    path in skins[skin].get("attachments", {}).get(slot, {}),
                    f"{name}: unknown deform {slot}/{path}",
                )
                timed(keys, name)
    if "events" in anim:
        for frame in timed(anim["events"], name):
            require(frame["name"] in events, f"{name}: unknown event {frame['name']}")
    slot_ids = {s: i for i, s in enumerate(refs["slots"])}
    for channel in ("drawOrder", "draworder"):
        if channel not in anim:
            continue
        for frame in timed(anim[channel], name):
            last = -1
            taken = set()
            for entry in frame.get("offsets", []):
                index = slot_ids.get(entry["slot"], -1)
                offset = entry.get("offset", 0)
                require(
                    index > last and type(offset) is int, f"{name}: invalid draw order slot or offset"
                )
                dest = index + offset
                require(
                    0 <= dest < len(slot_ids) and dest not in taken,
                    f"{name}: draw order collision or overflow",
                )
                last = index
                taken.add(dest)


def validate(data, atlas_path=None):
    """Validate a document, optionally resolving atlas regions and page pixels."""
    spine.check_version(data)
    bones = names(data["bones"], "bones")
    require(bones, "Missing root bone")
    seen = set()
    for n, b in bones.items():
        parent = b.get("parent")
        require(
            (not seen and parent is None) or parent in seen,
            f"{n}: missing or out-of-order parent {parent}",
        )
        seen.add(n)
    slots = names(data.get("slots", []), "slots")
    skins = names(data.get("skins", []), "skins")
    ik = names(data.get("ik", []), "ik")
    transforms = names(data.get("transform", []), "transform")
    paths = names(data.get("path", []), "path")
    for n, c in ik.items():
        chain = c["bones"]
        require(
            c["target"] in bones
            and c["target"] not in chain
            and len(chain) in (1, 2)
            and all(b in bones for b in chain),
            f"{n}: invalid IK chain or target",
        )
        if len(chain) == 2:
            require(bones[chain[1]].get("parent") == chain[0], f"{n}: disconnected IK chain")
    for group, targets in ((transforms, bones), (paths, slots)):
        for n, c in group.items():
            require(
                c["target"] in targets and all(b in bones for b in c["bones"]),
                f"{n}: invalid constraint reference",
            )
    stats = dict(
        bones=len(bones),
        slots=len(slots),
        skins=len(skins),
        ik=len(ik),
        attachments=0,
        meshes=0,
        weightedMeshes=0,
        vertices=0,
        triangles=0,
        multiWeightedVertices=0,
    )
    regions = None
    if atlas_path is not None:
        pages, regions = textures(atlas_path)
        stats.update(pages=len(pages), regions=sum(len(p.regions) for p in pages))
    attachments = set()
    for skin in skins.values():
        for slot, items in skin.get("attachments", {}).items():
            require(slot in slots, f"Unknown attachment slot: {slot}")
            for key, att in items.items():
                label = f"{skin['name']}/{slot}/{key}"
                attachments.add((slot, key))
                stats["attachments"] += 1
                kind = att.get("type", "region")
                if kind in ("region", "mesh", "linkedmesh") and regions is not None:
                    path = att.get("path", att.get("name", key))
                    require(path in regions, f"{label}: missing region {path}")
                if "parent" in att and kind in ("mesh", "linkedmesh"):
                    parent_skin = skins.get(att.get("skin", "default"), {})
                    require(
                        att["parent"] in parent_skin.get("attachments", {}).get(slot, {}),
                        f"{label}: unknown linked mesh",
                    )
                elif kind == "mesh":
                    for k, v in mesh_stats(att, len(bones), label).items():
                        stats[k] += v
                elif kind == "clipping" and "end" in att:
                    require(att["end"] in slots, f"{label}: unknown end slot")
    for slot, s in slots.items():
        require(s["bone"] in bones, f"{slot}: unknown bone {s['bone']}")
        key = s.get("attachment")
        require(key is None or (slot, key) in attachments, f"{slot}: unknown setup attachment {key}")
    refs = dict(bones=bones, slots=slots, ik=ik, transform=transforms, paths=paths, path=paths)
    for name, anim in data.get("animations", {}).items():
        check_animation(name, anim, refs, attachments, skins, data.get("events", {}))
    stats.update(animations=len(data.get("animations", {})), events=len(data.get("events", {})))
    return stats


def check(json_path, atlas_path=None):
    path = Path(json_path)
    return validate(spine.load(path), atlas_path or path.with_suffix(".atlas"))
