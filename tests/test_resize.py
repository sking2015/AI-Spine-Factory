import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from core import atlas, spine
from tests.test_core import fixture
from toolkit.inspect import inspect
from toolkit.resize import resize


class AtlasFixture(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "rig.json"
        self.out = self.root / "out"
        self.doc = fixture()
        self.doc["skeleton"].update(x=-4, y=2, width=8, height=6)
        self.doc["private"] = {"x": 10}
        spine.save(self.source, self.doc)
        red = Image.new("RGBA", (8, 4), "red")
        red.paste("blue", (0, 0, 4, 4))
        first = Image.new("RGBA", (8, 8), "lime")
        first.paste(red.transpose(Image.Transpose.ROTATE_90))
        first.save(self.root / "p.png")
        panel = atlas.region("panel", (0, 0, 8, 4))
        panel.fields.update(rotate="true", orig="12, 8", offset="2, 2")
        self.pages = [
            atlas.Page(
                "p.png",
                dict(size="8,8", format="RGBA8888", filter="Linear,Linear", repeat="none"),
                [panel, atlas.region("green", (4, 0, 4, 8))],
            )
        ]
        page, image = atlas.pack({"extra": red}, "q.png", limit=(20, 16))
        image.save(self.root / "q.png")
        self.pages.append(page)
        atlas.write(self.source.with_suffix(".atlas"), self.pages)


class ResizeTests(AtlasFixture):
    def test_geometry_and_timelines(self):
        d = self.doc
        d["ik"][0]["softness"] = 6
        d["transform"] = [dict(name="t", bones=["joint"], target="base", x=6, scaleX=2)]
        d["path"] = [
            dict(
                name="p",
                bones=["end"],
                target="a",
                positionMode="fixed",
                position=6,
                spacingMode="percent",
                spacing=0.2,
            )
        ]
        items = d["skins"][0]["attachments"]["a"]
        items["route"] = dict(type="path", vertexCount=3, vertices=[2, 4] * 3, lengths=[8])
        items["image"] = dict(path="green", width=10, height=20, x=4, rotation=20)
        d["events"] = {"hit": {}}
        d["animations"]["clip"] = dict(
            bones={"base": dict(translate=[dict(x=4, curve=[0, 0.3, 0.5, 1])], scale=[dict(y=0.2)])},
            ik={"contact": [dict(softness=4)]},
            paths={"p": dict(position=[dict(position=10)], spacing=[dict(spacing=0.5)])},
            events=[dict(name="hit", time=0.25)],
            deform={
                "default": {k: {"panel": [dict(offset=2, time=2, vertices=[2, -4])]} for k in "ab"}
            },
        )
        spine.save(self.source, d)
        report = resize(self.source, 0.5, "asset", self.out)
        self.assertEqual(report["before"]["animations"], report["after"]["animations"])
        self.assertEqual(
            report["after"]["animations"]["clip"],
            dict(duration=2, events=[dict(name="hit", time=0.25)]),
        )
        new = spine.load(self.out / "rig.json")
        self.assertEqual(new["private"], d["private"])
        self.assertEqual(new["bones"][0]["x"], 2)
        self.assertEqual(new["ik"][0]["softness"], 3)
        self.assertEqual(new["transform"][0], dict(d["transform"][0], x=3))
        self.assertEqual(new["path"][0], dict(d["path"][0], position=3))
        a = new["skins"][0]["attachments"]
        self.assertEqual(a["a"]["panel"]["vertices"], [v / 2 for v in items["panel"]["vertices"]])
        self.assertEqual(a["a"]["image"], dict(items["image"], width=5, height=10, x=2))
        self.assertEqual(a["a"]["route"]["lengths"], [4])
        mesh = a["b"]["panel"]
        old = d["skins"][0]["attachments"]["b"]["panel"]
        self.assertEqual(mesh["uvs"], old["uvs"])
        self.assertEqual(
            mesh["vertices"],
            [v / 2 if i % 9 in (2, 3, 6, 7) else v for i, v in enumerate(old["vertices"])],
        )
        clip = new["animations"]["clip"]
        self.assertEqual(clip["ik"]["contact"][0]["softness"], 2)
        self.assertEqual(
            clip["paths"]["p"], dict(position=[dict(position=5)], spacing=[dict(spacing=0.5)])
        )
        self.assertEqual(
            clip["bones"]["base"],
            dict(translate=[dict(x=2, curve=[0, 0.3, 0.5, 1])], scale=[dict(y=0.2)]),
        )
        for k in "ab":
            self.assertEqual(
                clip["deform"]["default"][k]["panel"], [dict(offset=2, time=2, vertices=[1, -2])]
            )

    def test_rotated_trim_and_pages(self):
        stats = inspect(self.source)
        self.assertEqual(stats["rgba8888Bytes"], 4 * (64 + 320))
        self.assertEqual(stats["utilization"], 96 / 384)
        self.assertEqual(stats["bytes"]["total"], sum(p.stat().st_size for p in self.root.iterdir()))
        for scale in (0.5, 0.37, 1.5):
            out = self.root / str(scale)
            resize(self.source, scale, "texture", out, filter="nearest")
            self.assertEqual((out / "rig.json").read_bytes(), self.source.read_bytes())
            p, q = atlas.read(out / "rig.atlas")
            with Image.open(out / p.name) as image:
                tile = p.regions[0].crop(image, restore=True)
                self.assertEqual(tile.size, (round(12 * scale), round(8 * scale)))
                self.assertEqual(tile.getpixel((0, 0))[3], 0)
                self.assertFalse(any(g for r, g, b, a in tile.getdata()))
                if scale == 0.5:
                    self.assertEqual(tile.getbbox(), (1, 1, 5, 3))
                    self.assertEqual(tile.getpixel((1, 1)), (0, 0, 255, 255))
                    self.assertEqual(tile.getpixel((4, 2)), (255, 0, 0, 255))
            self.assertTrue((out / q.name).exists())

    def test_guards_and_identity(self):
        for scale in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                resize(self.source, scale, "texture", self.out)
        with self.assertRaisesRegex(ValueError, "overwrite"):
            resize(self.source, 0.5, "asset", self.root)
        resize(self.source, 1, "asset", self.out)
        for f in self.out.iterdir():
            self.assertEqual(f.read_bytes(), (self.root / f.name).read_bytes())
        for change in (
            {"physics": []},
            {"skins": [dict(name="default", attachments={"a": {"panel": {"type": "mystery"}}})]},
        ):
            spine.save(self.source, {**self.doc, **change})
            with self.assertRaisesRegex(ValueError, "(?i)unsupported"):
                resize(self.source, 0.5, "asset", self.root / "bad")
        spine.save(self.source, self.doc)
        self.pages[0].fields["pma"] = "true"
        atlas.write(self.source.with_suffix(".atlas"), self.pages)
        with self.assertRaisesRegex(ValueError, "Unsupported atlas"):
            resize(self.source, 0.5, "texture", self.root / "bad")
        self.assertFalse((self.root / "bad/rig.json").exists())
