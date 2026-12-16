"""Generate dense poses separately from writing and editing Spine timelines."""

from math import isfinite


def curve(t, *pairs):
    if t <= pairs[0][0]:
        return pairs[0][1]
    for (a, x), (b, y) in zip(pairs, pairs[1:]):
        if t <= b:
            u = (t - a) / (b - a)
            return x + (y - x) * u * u * (3 - 2 * u)
    return pairs[-1][1]


def ease(t, a, b):
    return curve(t, (a, 0), (b, 1))


def gate(t, a, b, c, d):
    return curve(t, (a, 0), (b, 1), (c, 1), (d, 0))


def pulse(t, c, left, right):
    return curve(t, (c - left, 0), (c, 1), (c + right, 0))


def mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def _indices(vals, tolerance):
    """Split where linear reconstruction exceeds tolerance, retaining both endpoints."""
    last = len(vals) - 1

    def reduce(a, c):
        if c - a < 2:
            return
        error, i = max(
            (
                max(
                    abs(vals[i][j] - vals[a][j] - (vals[c][j] - vals[a][j]) * (i - a) / (c - a))
                    for j in range(len(vals[0]))
                ),
                i,
            )
            for i in range(a + 1, c)
        )
        if error > tolerance:
            reduce(a, i)
            ids.append(i)
            reduce(i, c)

    ids = [0]
    if last:
        reduce(0, last)
        ids.append(last)
    return ids


def make_timeline(poses, fps=30, tolerance=0.08, scale_tolerance=0.002):
    if not poses or fps <= 0 or any(p.keys() != poses[0].keys() for p in poses):
        raise ValueError("Poses need matching bones and a positive sample rate")
    if any(len(values) != 5 or not all(map(isfinite, values)) for p in poses for values in p.values()):
        raise ValueError("Each transform needs five finite values")
    tracks = {}
    for b in poses[0]:
        items = {}
        for ch, fields, offset, neutral in [
            ("translate", ["x", "y"], 0, (0, 0)),
            ("rotate", ["angle"], 2, (0,)),
            ("scale", ["x", "y"], 3, (1, 1)),
        ]:
            vals = [p[b][offset : offset + len(fields)] for p in poses]
            if all(all(abs(x - y) < 0.0001 for x, y in zip(v, neutral)) for v in vals):
                continue
            frames = []

            for i in _indices(vals, scale_tolerance if ch == "scale" else tolerance):
                frames.append(dict(time=i / fps, **dict(zip(fields, vals[i]))))
            items[ch] = frames
        if items:
            tracks[b] = items
    anim = {"bones": tracks}
    return anim


def sample(pose, frames, fps=30, loop=False, **options):
    """Sample at t=0..frames/fps. A pose maps bone names to (x,y,angle,sx,sy)."""
    if frames < 0 or fps <= 0:
        raise ValueError("Invalid duration or fps")
    poses = [pose(i / fps) for i in range(frames + 1)]
    if loop:
        poses[-1] = poses[0]
    return make_timeline(poses, fps, **options)


def key(time, interpolation="linear", **values):
    if not isfinite(time) or time < 0:
        raise ValueError("Expected nonnegative key time")
    return set_curve(dict(time=time, **values), interpolation)


def set_curve(frame, interpolation):
    """Change the segment leaving a key. Linear is encoded by omitting curve fields."""
    values = {}
    if interpolation == "stepped":
        values["curve"] = "stepped"
    elif interpolation != "linear":
        x1, y1, x2, y2 = interpolation
        if not all(map(isfinite, (x1, y1, x2, y2))):
            raise ValueError("Invalid Bezier control points")
        values.update(curve=x1, c2=y1, c3=x2, c4=y2)
    for field in ("curve", "c2", "c3", "c4"):
        frame.pop(field, None)
    frame.update(values)
    return frame


def put_key(animation, path, frame):
    """Insert in time order or update one key in place. Preserve unrelated fields."""
    if not path:
        raise ValueError("Missing timeline path")
    target = animation
    for part in path[:-1]:
        target = target.setdefault(part, {})
    keys = target.setdefault(path[-1], [])
    t = frame.get("time", 0)
    for i, old in enumerate(keys):
        if old.get("time", 0) == t:
            if "curve" in frame:
                set_curve(old, "linear")
            old.update(frame)
            return old
        if old.get("time", 0) > t:
            keys.insert(i, frame)
            return frame
    keys.append(frame)
    return frame


def attachment(anim, slot, time, name):
    return put_key(anim, ("slots", slot, "attachment"), key(time, name=name))


def color(anim, slot, time, rgba, interpolation="linear"):
    return put_key(anim, ("slots", slot, "color"), key(time, interpolation, color=rgba))


def draw_order(anim, time, offsets=()):
    """offsets are (slot, relative offset) in setup slot order. Empty restores it."""
    frame = key(time)
    if offsets:
        frame["offsets"] = [dict(slot=n, offset=d) for n, d in offsets]
    field = "draworder" if "draworder" in anim else "drawOrder"
    result = put_key(anim, (field,), frame)
    if not offsets:
        result.pop("offsets", None)
    return result


def event(anim, time, name, **values):
    # Two events at the same timestamp are distinct.
    events = anim.setdefault("events", [])
    frame = key(time, name=name, **values)
    events.append(frame)
    events.sort(key=lambda e: e.get("time", 0))
    return frame


def add(data, name, animation=None):
    animations = data.setdefault("animations", {})
    if name in animations:
        raise ValueError(f"Animation already exists: {name}")
    animations[name] = animation if animation is not None else {}
    return animations[name]
