"""Verify the real browser's downloaded bundles against independent CLI runs."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image

from toolkit.inspect import inspect
from workbench.server import SAMPLE

OUT = Path("build/m3")


def cli(tool, source, output, *options):
    subprocess.run(
        [sys.executable, "-m", "toolkit." + tool, str(source), "--output", str(output), *options],
        check=True,
        capture_output=True,
    )
    return output / source.name


def main():
    hashes = {}
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = SAMPLE / "cerberus.json"
        resize = cli("resize", src, root / "resize", "--scale", "0.5", "--mode", "asset")
        args = ["--mode", "compact", "--block", "4", "--colors", "32"]
        for name, file in [
            ("original", src),
            ("resize", resize),
            ("compact", cli("pixelate", src, root / "compact", *args)),
            ("combined", cli("pixelate", resize, root / "combined", *args)),
        ]:
            with ZipFile(OUT / (name + ".zip")) as archive:
                stats = inspect(file)
                hashes[name] = {"bytes": stats["bytes"], "page": stats["textures"][0], "sha256": {}}
                for ext in (".json", ".atlas", ".png"):
                    expected = file.with_suffix(ext)
                    content = archive.read(expected.name)
                    assert content == expected.read_bytes(), (name, ext)
                    hashes[name]["sha256"][expected.name] = hashlib.sha256(content).hexdigest()
                if name == "combined":
                    saved = json.loads(archive.read("stats.json"))
                    assert saved.pop("paletteSize") == 32 and saved == stats
    # Compare flame silhouettes at 1440 x 900 (ignore labels and controls).
    for name in ("sync", "resize", "equal", "combined"):
        image = Image.open(OUT / (name + ".png"))
        widths = []
        for left in (20, 550):
            tile = image.crop((left, 206, left + 522, 445))
            x, _, right, _ = tile.getchannel("R").point(lambda v: 255 if v > 150 else 0).getbbox()
            widths.append(right - x)
        expected = 0.5 if name in ("resize", "combined") else 1
        assert abs(widths[1] / widths[0] - expected) < 0.04, (name, widths)
        hashes[name + "Widths"] = widths
    (OUT / "verified.json").write_text(json.dumps(hashes, indent=2), encoding="utf8")
    print("12 files match CLI and source. Screen-space checks passed.")


if __name__ == "__main__":
    main()
