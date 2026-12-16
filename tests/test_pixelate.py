import numpy as np
from PIL import Image

from core import atlas
from tests.test_resize import AtlasFixture
from toolkit.pixelate import pixelate
from toolkit.resize import resize


def tiles(folder):
    for page in atlas.read(folder / "rig.atlas"):
        with Image.open(folder / page.name) as image:
            for r in page.regions:
                yield np.array(r.crop(image))


class PixelTests(AtlasFixture):
    def test_shared_palette_rotation_and_repeatability(self):
        # Three distinct colors across two pages, with adjacent green and rotated red/blue.
        result = pixelate(self.source, self.out, block=2, colors=2, mode="compact", dither=True)
        self.assertEqual(result["before"]["paletteSize"], 3)
        rgb = set()
        for tile in tiles(self.out):
            rgb.update(map(tuple, tile[tile[:, :, 3] > 0, :3]))
        self.assertEqual(len(rgb), 2)
        self.assertEqual(result["after"]["paletteSize"], len(rgb))
        self.assertEqual((self.out / "rig.json").read_bytes(), self.source.read_bytes())
        pages = atlas.read(self.out / "rig.atlas")
        self.assertTrue(all(p.fields["filter"] == "Nearest,Nearest" for p in pages))
        self.assertEqual(atlas.pair(pages[0].regions[0].fields["offset"]), (1, 1))
        repeat = self.root / "repeat"
        pixelate(self.source, repeat, block=2, colors=2, mode="compact", dither=True)
        for f in repeat.iterdir():
            self.assertEqual(f.read_bytes(), (self.out / f.name).read_bytes())
        resize(self.out / "rig.json", 0.5, "asset", self.root / "after", filter="nearest")

    def test_alpha_and_invisible_colors(self):
        page = self.root / "p.png"
        with Image.open(page) as image:
            image.putpixel((0, 0), (255, 255, 0, 0))
            image.putpixel((0, 1), (255, 0, 0, 120))
            image.save(page)
        result = pixelate(self.source, self.out, block=3, preserve_alpha=True)
        self.assertEqual(result["before"]["paletteSize"], 3)
        for a, b in zip(tiles(self.root), tiles(self.out), strict=True):
            np.testing.assert_array_equal(a[:, :, 3], b[:, :, 3])
        panel = next(tiles(self.out))
        self.assertFalse(panel[:, :, 1].any())
        hard = self.root / "hard"
        pixelate(self.source, hard, alpha_threshold=128, filter="linear")
        self.assertEqual(set(np.unique(next(tiles(hard))[:, :, 3])), {0, 255})
        self.assertEqual(atlas.read(hard / "rig.atlas")[0].fields["filter"], "Linear,Linear")

    def test_vanishing_part_and_guards(self):
        page = self.root / "q.png"
        patch = Image.new("RGBA", (20, 16), (255, 0, 0, 0))
        patch.putpixel((7, 7), (10, 40, 90, 100))
        patch.save(page)
        result = pixelate(self.source, self.out, block=16, mode="compact", alpha_threshold=250)
        self.assertIn("q.png/extra", " ".join(result["warnings"]))
        self.assertEqual(list(tiles(self.out))[-1][0, 0, 3], 255)
        for options in ({"block": 0}, {"colors": 257}, {"alpha_threshold": 1, "preserve_alpha": True}):
            with self.assertRaises(ValueError):
                pixelate(self.source, self.root / "bad", **options)
        with self.assertRaisesRegex(ValueError, "overwrite"):
            pixelate(self.source, self.root)
