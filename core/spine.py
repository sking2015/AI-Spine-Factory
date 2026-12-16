"""Small append-oriented facade over Spine 3.8 JSON. No lossy schema conversion."""

import json
import re
from pathlib import Path


def check_version(data):
    version = data.get("skeleton", {}).get("spine", "")
    if not isinstance(version, str) or not re.fullmatch(r"3\.8\.\d+", version):
        raise ValueError(f"Expected Spine 3.8.x, got {version!r}")


def _invalid_constant(token):
    raise ValueError(f"Invalid JSON number: {token}")


def load(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"), parse_constant=_invalid_constant)
    if not isinstance(data, dict):
        raise ValueError("Expected a Spine JSON object")
    check_version(data)
    return data


def save(path, data):
    check_version(data)
    encoded = json.dumps(data, separators=(",", ":"), allow_nan=False)
    Path(path).write_text(encoded, encoding="utf8")


def new(version="3.8.99", **metadata):
    data = dict(
        skeleton=dict(spine=version, **metadata),
        bones=[],
        slots=[],
        ik=[],
        skins=[dict(name="default", attachments={})],
        events={},
        animations={},
    )
    check_version(data)
    return data


def clean(z):
    """Opt in to five-decimal precision on generated values only."""
    if isinstance(z, float):
        return int(z) if z.is_integer() else round(z, 5)
    if isinstance(z, dict):
        return {k: clean(v) for k, v in z.items()}
    if isinstance(z, list):
        return [clean(v) for v in z]
    return z


def find(items, name):
    for item in items:
        if item["name"] == name:
            return item
    raise KeyError(name)


def append_named(data, section, name, **fields):
    items = data.setdefault(section, [])
    if not name or any(item["name"] == name for item in items):
        raise ValueError(f"Empty or repeated {section} name: {name}")
    item = dict(name=name, **fields)
    items.append(item)
    return item


def add_bone(data, name, parent=None, **fields):
    if parent is not None:
        find(data.get("bones", []), parent)
        fields = dict(parent=parent, **fields)
    elif data.get("bones"):
        raise ValueError("Only the first bone can be a root")
    return append_named(data, "bones", name, **fields)


def add_slot(data, name, bone, **fields):
    find(data.get("bones", []), bone)
    return append_named(data, "slots", name, bone=bone, **fields)


def add_skin(data, name, **fields):
    return append_named(data, "skins", name, attachments={}, **fields)


def add_attachment(data, slot, name, attachment, skin="default"):
    find(data["slots"], slot)
    target = find(data["skins"], skin).setdefault("attachments", {}).setdefault(slot, {})
    if name in target:
        raise ValueError(f"Duplicate attachment: {skin}/{slot}/{name}")
    target[name] = attachment
    return attachment
