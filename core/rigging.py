"""Setup pose, regular grid meshes, weighted vertex encoding and IK."""

from math import cos, isfinite, radians, sin

from . import spine


def rot(x, y, a):
    s, c = sin(radians(a)), cos(radians(a))
    return x * c - y * s, x * s + y * c


def world_matrices(bones):
    """Build setup transforms in parent-first order, before runtime constraints."""
    result = {}
    for bone in bones:
        name = bone["name"]
        if bone.get("transform", "normal") != "normal":
            raise ValueError(f"Unsupported transform inheritance: {name}")
        angle = bone.get("rotation", 0)
        rx = radians(angle + bone.get("shearX", 0))
        ry = radians(angle + 90 + bone.get("shearY", 0))
        sx, sy = bone.get("scaleX", 1), bone.get("scaleY", 1)
        a, b, c, d = cos(rx) * sx, cos(ry) * sy, sin(rx) * sx, sin(ry) * sy
        x, y = bone.get("x", 0), bone.get("y", 0)
        if "parent" in bone:
            A, B, C, D, tx, ty = result[bone["parent"]]
            x, y = A * x + B * y + tx, C * x + D * y + ty
            a, b, c, d = A * a + B * c, A * b + B * d, C * a + D * c, C * b + D * d
        result[name] = (a, b, c, d, x, y)
    return result


def to_world(matrix, x, y):
    a, b, c, d, tx, ty = matrix
    return a * x + b * y + tx, c * x + d * y + ty


def to_local(matrix, x, y):
    a, b, c, d, tx, ty = matrix
    det = a * d - b * c
    if abs(det) < 1e-12:
        raise ValueError("Singular bone transform")
    return ((x - tx) * d - (y - ty) * b) / det, ((y - ty) * a - (x - tx) * c) / det


def blend(t, bns):
    t = max(0, min(len(bns) - 1, t))
    i = int(t)
    if t - i < 0.00001:
        return [(bns[i], 1)]
    return [(bns[i], 1 - t + i), (bns[i + 1], t - i)]


def clockwise_uv(uv):
    if len(uv) % 2:
        raise ValueError("UVs must be pairs")
    return [q for i in range(0, len(uv), 2) for q in (1 - uv[i + 1], uv[i])]


def encode_weights(weights, index):
    weights = list(weights)
    if not weights or abs(sum(m[3] for m in weights) - 1) >= 0.00001:
        raise ValueError("Weights must sum to one")
    encoded = [len(weights)]
    for rb, xx, yy, t in weights:
        if not (0 <= t <= 1 and isfinite(xx) and isfinite(yy)):
            raise ValueError("Invalid influence")
        encoded.extend((index[rb], xx, yy, t))
    return encoded


def grid(rect, nx, ny, fn=None, index=None):
    """fn(x,y) returns influences in bone space. Without fn, use unweighted XY."""
    x, y, w, h = rect
    if min(nx, ny, w, h) <= 0:
        raise ValueError("Expected a positive grid and size")
    # Contour vertices first, followed by interior vertices
    order = (
        [(i, 0) for i in range(nx)]
        + [(nx, j) for j in range(ny)]
        + [(i, ny) for i in range(nx, 0, -1)]
        + [(0, j) for j in range(ny, 0, -1)]
    )
    hull = len(order)
    order.extend((i, j) for j in range(1, ny) for i in range(1, nx))
    ids = {v: i for i, v in enumerate(order)}
    uv = []
    tri = []
    vert = []
    for i, j in order:
        u, v = i / nx, j / ny
        uv.extend((u, v))
        px, py = x + w * u, -y - h * v
        if fn is None:
            vert.extend((px, py))
        else:
            vert.extend(encode_weights(fn(px, py), index))
        if i < nx and j < ny:
            a, c, d, e = [ids[m] for m in [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]]
            tri.extend((a, c, d, a, d, e))
    return dict(type="mesh", uvs=uv, triangles=tri, vertices=vert, hull=hull, width=w, height=h)


class Rig:
    """One target document and its part rectangles. Append bones to retain indices."""

    def __init__(self, data, rects=None, skin="default"):
        self.data = data
        self.rects = rects or {}
        self.skin = skin
        self.index = {b["name"]: i for i, b in enumerate(data.get("bones", []))}
        self.setup = {
            b["name"]: (b.get("x", 0), b.get("y", 0), b.get("rotation", 0))
            for b in data.get("bones", [])
        }

    def bone(self, n, parent=None, x=0, y=0, r=0, length=0, **fields):
        params = dict(x=x, y=y, rotation=r) if parent or x or y or r else {}
        if length:
            params["length"] = length
        spine.add_bone(self.data, n, parent, **params, **fields)
        self.index[n] = len(self.data["bones"]) - 1
        self.setup[n] = (x, y, r)
        return n

    def slot(self, n, b, path, attachment, col=None, visible=True, **fields):
        params = dict(attachment=path) if visible else {}
        if col:
            params["color"] = col
        spine.find(self.data["skins"], self.skin)
        spine.add_slot(self.data, n, b, **params, **fields)
        return spine.add_attachment(self.data, n, path, attachment, self.skin)

    def region(self, n, b, path=None, scale=1, angle=0, offset=(0, 0), col=None, sy=None, **fields):
        path = path or n
        x, y, w, h = self.rects[path]
        sy = scale if sy is None else sy
        xx, yy = rot((x + w / 2) * scale, -(y + h / 2) * sy, angle)
        return self.slot(
            n,
            b,
            path,
            dict(x=xx + offset[0], y=yy + offset[1], width=w * scale, height=h * sy, rotation=angle),
            col,
            **fields,
        )

    def mesh(self, n, b, path, nx, ny, fn=None, col=None, **fields):
        mesh = grid(self.rects[path], nx, ny, fn, self.index)
        return self.slot(n, b, path, mesh, col, **fields)

    def ik(self, name, bones, target, bend=True, mix=1, order=None, **fields):
        chain = list(bones)
        if len(chain) not in (1, 2) or target in chain:
            raise ValueError("Expected one or two bones with a separate IK target")
        for b in [*chain, target]:
            spine.find(self.data["bones"], b)
        if len(chain) == 2 and spine.find(self.data["bones"], chain[1]).get("parent") != chain[0]:
            raise ValueError("IK requires consecutive bones")
        if order is None:
            order = sum(len(self.data.get(k, [])) for k in ("ik", "transform", "path"))
        return spine.append_named(
            self.data,
            "ik",
            name,
            order=order,
            bones=chain,
            target=target,
            bendPositive=bend,
            mix=mix,
            **fields,
        )
