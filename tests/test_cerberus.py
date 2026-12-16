"""Offline checks. The full SVG-to-PNG test is python -m examples.cerberus --verify."""

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from core import atlas, spine, validation
from examples.cerberus import increment, rig
from examples.cerberus.__main__ import compare, generate
from examples.cerberus.art import FX, Art
from examples.cerberus.regression import HERE, check_capture
from viewer.project import playback_config

BASE = HERE / "reference/s1/cerberus.json"
DELTA = HERE / "reference/s11/cerberus.json"


class RegressionTests(unittest.TestCase):
    def test_increment_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate(Path(tmp), increment_only=True)
            compare(Path(tmp), increment_only=True)
            self.assertFalse((Path(tmp) / "s1").exists())

    def test_generate_json_and_preserve_old_content(self):
        art = Art()
        art.vectors()
        art.effects()
        self.assertEqual(len(art.sources), 25)
        doc, setup = rig.generate(art.rects)
        original = spine.load(BASE)
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "result.json"
            spine.save(file, doc)
            self.assertEqual(file.read_bytes(), BASE.read_bytes())
            delta = increment.extend(spine.clean(spine.load(file)), setup, art.rects)
            spine.save(file, delta)
            self.assertEqual(file.read_bytes(), DELTA.read_bytes())
        for field in ("bones", "slots"):
            self.assertEqual(delta[field][: len(original[field])], original[field])
        self.assertEqual(delta["ik"], original["ik"])
        for n, v in original["animations"].items():
            self.assertEqual(delta["animations"][n], v)
        for n, v in original["skins"][0]["attachments"].items():
            self.assertEqual(delta["skins"][0]["attachments"][n], v)
        with self.assertRaisesRegex(ValueError, "Existing animation"):
            increment.extend(delta, setup, art.rects)

    def test_bundles(self):
        for path, expected in [
            (BASE, (44, 35, 11, 634, 964, 22, 5)),
            (DELTA, (62, 44, 14, 940, 1444, 25, 9)),
        ]:
            with self.subTest(path=path):
                result = validation.check(path)
                self.assertEqual(
                    tuple(
                        result[k]
                        for k in (
                            "bones",
                            "slots",
                            "weightedMeshes",
                            "vertices",
                            "triangles",
                            "regions",
                            "animations",
                        )
                    ),
                    expected,
                )
                config = playback_config(path, {})
                self.assertEqual(config["clips"], list(spine.load(path)["animations"]))
                self.assertEqual(len(config["ik"]), 4)

    def test_append_only_atlas(self):
        source, target = [p.with_suffix(".atlas") for p in (BASE, DELTA)]
        self.assertTrue(target.read_bytes().startswith(source.read_bytes()))
        original = Image.open(BASE.with_suffix(".png")).convert("RGBA")
        extended = Image.open(DELTA.with_suffix(".png")).convert("RGBA")
        (page,) = atlas.read(target)
        self.assertEqual({r.name: r.rect for r in page.regions[-3:]}, FX)
        for name, (x, y, w, h) in FX.items():
            rect = x, y, x + w, y + h
            self.assertIsNone(original.crop(rect).getbbox(), name)
            self.assertIsNotNone(extended.crop(rect).getbbox(), name)
            extended.paste(original.crop(rect), (x, y))
        self.assertEqual(extended.tobytes(), original.tobytes())

    def test_loop_seams_and_events(self):
        clips = spine.load(DELTA)["animations"]
        for name in ("idle", "walk", "run"):
            for channels in clips[name]["bones"].values():
                for keys in channels.values():
                    self.assertEqual(keys[0], dict(keys[-1], time=0))
        self.assertEqual([e["int"] for e in clips["attack_combo"]["events"]], [1, 2, 3])
        self.assertEqual(clips["attack_bite"]["events"], [dict(time=0.4, name="attack_hit")])
        self.assertEqual(
            [e["name"] for e in clips["attack_breath"]["events"]],
            ["breath_start", "breath_hit", "breath_end"],
        )

    def test_recorded_creator_samples(self):
        result = check_capture(HERE / "evidence")
        self.assertEqual(len(result["clips"]), 9)
