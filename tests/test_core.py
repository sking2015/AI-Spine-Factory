import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from core import animation as anim
from core import atlas, drawing, rigging, spine, validation


def fixture():
    data = spine.new()
    rig = rigging.Rig(data, {"panel": (-1, -1, 2, 2)})
    rig.bone("base", x=4, y=-3, r=90)
    rig.bone("joint", "base", 1, 0, length=2)
    rig.bone("end", "joint", 2, 0, length=1)
    rig.bone("target", "base", 1, 3)
    rig.ik("contact", ["joint", "end"], "target")
    rig.mesh("a", "joint", "panel", 1, 1)
    rig.mesh(
        "b",
        "joint",
        "panel",
        2,
        1,
        lambda x, y: [("joint", x, y, 0.25), ("end", x - 2, y, 0.75)],
        visible=False,
    )
    return data


class DocumentTests(unittest.TestCase):
    def test_round_trip_preserves_unrecognized_data_and_precision(self):
        doc = fixture()
        doc["custom"] = [False, None, 1.1234567890123, "中文"]
        doc["skins"][0]["attachments"]["a"]["panel"]["private"] = {"matrix": [1, 2]}
        spine.add_skin(doc, "other", custom=True)
        spine.add_slot(doc, "c", "base")
        spine.add_attachment(doc, "c", "decal", dict(path="panel"), skin="other")
        doc["animations"]["a"] = {"vendor": {"opaque": True}}
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "copy.json"
            spine.save(file, doc)
            obj = spine.load(file)
            self.assertEqual(obj, doc)
            anim.add(obj, "b")
            self.assertEqual(obj["animations"]["a"], doc["animations"]["a"])
            self.assertEqual(validation.validate(obj)["skins"], 2)
            with self.assertRaises(ValueError):
                anim.add(obj, "a")
            with self.assertRaises(ValueError):
                spine.add_attachment(obj, "c", "decal", {}, skin="other")
            with self.assertRaises(ValueError):
                spine.new("4.2.0")

    def test_grid_and_coordinates(self):
        doc = fixture()
        stats = validation.validate(doc)
        self.assertEqual(
            [stats[k] for k in ("meshes", "weightedMeshes", "vertices", "triangles")], [2, 1, 10, 6]
        )
        self.assertEqual(
            doc["skins"][0]["attachments"]["a"]["panel"]["vertices"], [-1, 1, 1, 1, 1, -1, -1, -1]
        )
        self.assertEqual(rigging.clockwise_uv([0.1, 0.25, 0.0, 1.0]), [0.75, 0.1, 0.0, 0.0])
        matrices = rigging.world_matrices(doc["bones"])
        x, y = rigging.to_world(matrices["end"], 0, 0)
        self.assertAlmostEqual(x, 4)
        self.assertAlmostEqual(y, 0)
        doc["bones"][1].update(scaleY=-0.5, shearX=12)
        m = rigging.world_matrices(doc["bones"])["end"]
        x, y = rigging.to_local(m, *rigging.to_world(m, 3, 4))
        self.assertAlmostEqual(x, 3)
        self.assertAlmostEqual(y, 4)
        with self.assertRaises(ValueError):
            rigging.encode_weights([("joint", 1, 2, 0.3)], {"joint": 0})

    def test_animation_edit(self):
        doc = fixture()
        clip = anim.add(
            doc, "motion", anim.sample(lambda t: {"joint": (t, 0, 90 * t, 1, 1)}, 12, fps=12)
        )
        self.assertEqual(len(clip["bones"]["joint"]["rotate"]), 2)
        path = ("bones", "joint", "rotate")
        anim.put_key(clip, path, anim.key(0.5, (0.2, 0, 0.8, 1), angle=30, vendor=1))
        frame = clip["bones"]["joint"]["rotate"][1]
        self.assertEqual(frame["c3"], 0.8)
        anim.put_key(clip, path, anim.key(0.5, "stepped", angle=35))
        self.assertEqual(frame, dict(time=0.5, curve="stepped", angle=35, vendor=1))
        anim.set_curve(frame, "linear")
        self.assertEqual(frame, dict(time=0.5, angle=35, vendor=1))
        anim.attachment(clip, "b", 0, "panel")
        anim.attachment(clip, "b", 1, None)
        anim.color(clip, "b", 0, "ffcc00ff")
        anim.draw_order(clip, 0.4, [("a", 1)])
        anim.draw_order(clip, 0.7)
        doc["events"]["cue"] = {"int": 1}
        for i in (2, 3):
            anim.event(clip, 0.5, "cue", int=i)
        self.assertEqual(len(clip["events"]), 2)
        validation.validate(doc)
        self.assertEqual(doc["events"]["cue"], {"int": 1})

    def test_invalid_references(self):
        for label, damage in [
            ("parent", lambda d: d["bones"][1].update(parent="end")),
            ("unknown bone", lambda d: d["slots"][0].update(bone="absent")),
            ("IK", lambda d: d["ik"][0].update(target="absent")),
            ("unknown target", lambda d: d["animations"].update(bad={"bones": {"absent": {}}})),
            ("unknown event", lambda d: anim.event(anim.add(d, "bad"), 0, "absent")),
            ("unknown attachment", lambda d: anim.attachment(anim.add(d, "bad"), "b", 0, "absent")),
            ("draw order", lambda d: anim.draw_order(anim.add(d, "bad"), 0, [("a", 2)])),
            (
                "key time",
                lambda d: d["animations"].update(
                    bad={"bones": {"joint": {"rotate": [{"time": 1}, {}]}}}
                ),
            ),
        ]:
            with self.subTest(label):
                doc = fixture()
                damage(doc)
                with self.assertRaisesRegex(ValueError, label):
                    validation.validate(doc)

    def test_invalid_mesh(self):
        for field, index, value, error in [
            ("triangles", 0, 999, "triangle"),
            ("uvs", 0, float("nan"), "UV"),
            ("vertices", 0, 100, "influence"),
            ("vertices", 1, 8, "bone index"),
            ("vertices", 4, 0.15, "weight sum"),
            ("vertices", 4, -1, "weight range"),
        ]:
            with self.subTest(error):
                doc = fixture()
                doc["skins"][0]["attachments"]["b"]["panel"][field][index] = value
                with self.assertRaisesRegex(ValueError, error):
                    validation.validate(doc)


class TextureTests(unittest.TestCase):
    def test_drawing_bleed(self):
        canvas = drawing.Drawing()
        canvas.start("p", -2, -2, 4, 4)
        canvas.grad("g", "000000 ffffff")
        canvas.group("rotate(90)")
        canvas.p("M0 0L1 0L0 1Z", "@g")
        canvas.line("M0 0L1 1", "ff00ff")
        canvas.end()
        canvas.finish()
        self.assertIn("url(#g)", canvas.sources["p"])
        image = Image.new("RGBA", (3, 3))
        image.putpixel((1, 1), (210, 20, 50, 255))
        result = drawing.prepare(image, image.size, bleed=1)
        self.assertEqual(result.getpixel((0, 1)), (210, 20, 50, 0))
        self.assertEqual(image.getchannel("A").tobytes(), result.getchannel("A").tobytes())

    def test_pack_append_and_validate(self):
        with TemporaryDirectory() as tmp:
            src = Path(tmp) / "one.atlas"
            dest = Path(tmp) / "new/two.atlas"
            patch = Image.new("RGBA", (4, 6), (51, 71, 201, 255))
            page, img = atlas.pack({"panel": patch}, "sheet.png", limit=(32, 32), margin=2, extrusion=1)
            self.assertEqual(img.getpixel((1, 2)), patch.getpixel((0, 0)))
            self.assertEqual(img.getpixel((0, 2)), (0, 0, 0, 0))
            img.save(src.parent / page.name)
            atlas.write(src, [page], newline="\r\n")
            self.assertEqual(atlas.read(src), [page])
            atlas.append(src, dest, {"more": (18, 4, patch)}, gap=2)
            self.assertTrue(dest.read_bytes().startswith(src.read_bytes()))
            self.assertEqual(validation.validate(fixture(), dest)["regions"], 2)
            with self.assertRaisesRegex(ValueError, "conflicts"):
                atlas.append(src, dest, {"another": (1, 1, patch)})
            with self.assertRaisesRegex(ValueError, "No space"):
                atlas.pack({"panel": patch}, "sheet.png", limit=(3, 3))
            page.regions[0].name = "different"
            atlas.write(src, [page])
            with self.assertRaisesRegex(ValueError, "missing region"):
                validation.validate(fixture(), src)
            page.name = "missing.png"
            atlas.write(src, [page])
            with self.assertRaisesRegex(ValueError, "texture"):
                validation.validate(fixture(), src)

    def test_multipage_rotated_and_trimmed(self):
        r = atlas.Region("part", dict(rotate="true", xy="0,0", size="3,2", offset="2,1", orig="6,4"))
        self.assertEqual(r.rect, (0, 0, 2, 3))
        img = Image.new("RGBA", (2, 3), "red")
        img.putpixel((0, 0), (0, 255, 0, 255))
        restored = r.crop(img, restore=True)
        self.assertEqual(restored.size, (6, 4))
        self.assertEqual(restored.getpixel((4, 1)), (0, 255, 0, 255))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.atlas"
            pages = [atlas.Page("one.png", dict(custom="value"), [r]), atlas.Page("two.png", {}, [r])]
            atlas.write(path, pages)
            self.assertEqual(atlas.read(path), pages)
