"""Convert Spine 3.8 art to pixel blocks with an optional character-wide palette."""

import argparse
import json

import cv2
import numpy as np
from PIL import Image

from core import drawing
from core.validation import require
from toolkit.inspect import summary
from toolkit.resize import _convert, _pack, _round, _tiles

# Centered ordered dithering in upright region coordinates.
_BAYER = (
    np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.int16) * 2 - 15
)


def _visible(arr):
    return arr[arr[:, :, 3] != 0, :3]


def _count(samples):
    rgb = np.concatenate(samples).astype(np.uint32)
    return int(np.unique((rgb[:, 0] << 16) | (rgb[:, 1] << 8) | rgb[:, 2]).size)


def _palette(samples, colors):
    rgb = np.concatenate(samples)
    if not len(rgb):
        return None
    # No transparent padding in the histogram, even on partially empty pages.
    indexed = Image.fromarray(rgb.reshape(1, -1, 3)).quantize(colors, method=Image.Quantize.MEDIANCUT)
    return np.array(indexed.getpalette(), dtype=np.float32).reshape(-1, 3)


def _map(arr, palette, dither, grid):
    y, x = np.nonzero(arr[:, :, 3])
    if not len(x):
        return
    rgb = arr[y, x, :3]
    if dither:
        gx = ((2 * x + 1) * grid[0]) // (2 * arr.shape[1])
        gy = ((2 * y + 1) * grid[1]) // (2 * arr.shape[0])
        rgb = np.clip(rgb + _BAYER[gy % 4, gx % 4, None], 0, 255).astype(np.uint8)
    if palette is not None:
        # Match exactly to the shared palette without building an N x K distance matrix.
        _, indices = cv2.batchDistance(
            rgb.astype(np.float32), palette, cv2.CV_32F, normType=cv2.NORM_L2SQR, K=1
        )
        rgb = palette[indices[:, 0]]
    arr[y, x, :3] = rgb


def _sample(tile, dims, threshold, label, warnings):
    # Pillow filters RGBA in premultiplied space. BOX avoids bright ringing on dark outlines.
    arr = np.array(tile.resize(dims, Image.Resampling.BOX))
    alpha = arr[:, :, 3]
    peak = int(alpha.argmax())
    sampled = bool(alpha.flat[peak])
    if threshold is not None:
        alpha[:] = np.where(alpha >= threshold, 255, 0)
    if not alpha.any() and tile.getbbox():
        original = np.asarray(tile)
        y, x = np.unravel_index(original[:, :, 3].argmax(), original.shape[:2])
        if sampled:
            row, col = divmod(peak, dims[0])
            arr[row, col, 3] = 255
        else:
            row, col = y * dims[1] // tile.height, x * dims[0] // tile.width
            arr[row, col] = original[y, x]
            if threshold is not None:
                arr[row, col, 3] = 255
        warnings.append(f"{label}: rescued one pixel after downsampling or alpha threshold")
    return arr


def pixelate(
    json_path,
    output,
    *,
    block=1,
    colors=None,
    mode="preserve",
    dither=False,
    alpha_threshold=None,
    preserve_alpha=False,
    atlas_path=None,
    filter="nearest",
    max_page_pixels=None,
):
    """Write a new bundle. None means unlimited RGB or no alpha threshold."""
    require(type(block) is int and block > 0, "Block must be a positive integer")
    require(
        colors is None or type(colors) is int and 2 <= colors <= 256, "Colors must be 2..256 or None"
    )
    require(mode in ("compact", "preserve"), "Expected compact or preserve")
    require(filter in ("linear", "nearest"), "Expected nearest or linear")
    require(
        alpha_threshold is None or type(alpha_threshold) is int and 1 <= alpha_threshold <= 255,
        "Alpha threshold must be 1..255",
    )
    require(not (preserve_alpha and alpha_threshold is not None), "Choose one alpha mode")
    warnings = []
    counts = []
    scale = 1 / block if mode == "compact" else 1

    def render(pages, folder, stage):
        inputs = []
        batches = []
        for page in pages:
            page.fields["filter"] = "Nearest,Nearest" if filter == "nearest" else "Linear,Linear"
            size, tiles = _tiles(page, folder / page.name, scale)
            batch = []
            for region, (tile, dims) in zip(page.regions, tiles, strict=True):
                inputs.append(_visible(np.asarray(tile)))
                low = tuple(max(1, _round(d / block)) for d in tile.size)
                arr = _sample(tile, low, alpha_threshold, f"{page.name}/{region.name}", warnings)
                if preserve_alpha and mode == "preserve" and block > 1:
                    arr = np.array(Image.fromarray(arr).resize(dims, Image.Resampling.NEAREST))
                    original = np.asarray(tile)
                    lost = (arr[:, :, 3] == 0) & (original[:, :, 3] != 0)
                    arr[lost] = original[lost]
                    arr[:, :, 3] = original[:, :, 3]
                batch.append((arr, dims, low))
            batches.append((page, size, batch))
        counts.append(_count(inputs))
        inputs.clear()
        palette = None
        if colors is not None:
            palette = _palette([_visible(a) for _, _, batch in batches for a, _, _ in batch], colors)
        outputs = []
        for page, size, batch in batches:
            parts = []
            for arr, dims, grid in batch:
                _map(arr, palette, dither, grid)
                outputs.append(_visible(arr))
                tile = Image.fromarray(arr).resize(dims, Image.Resampling.NEAREST)
                parts.append(drawing.prepare(tile, dims))
            _pack(
                page,
                stage / page.name,
                size,
                scale,
                parts,
                repack=mode == "compact",
                max_page_pixels=max_page_pixels,
            )
        counts.append(_count(outputs))

    result = _convert(json_path, atlas_path, output, render)
    result["before"]["paletteSize"], result["after"]["paletteSize"] = counts
    result["warnings"] = warnings
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("--output", required=True)
    parser.add_argument("--atlas")
    parser.add_argument("--mode", choices=("preserve", "compact"), default="preserve")
    parser.add_argument("--block", type=int, default=1)
    parser.add_argument(
        "--colors", type=lambda s: None if s == "unlimited" else int(s), metavar="N|unlimited"
    )
    parser.add_argument("--dither", action="store_true")
    alpha = parser.add_mutually_exclusive_group()
    alpha.add_argument("--alpha-threshold", type=int)
    alpha.add_argument("--preserve-alpha", action="store_true")
    parser.add_argument("--filter", choices=("nearest", "linear"), default="nearest")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = pixelate(
            args.source,
            args.output,
            block=args.block,
            colors=args.colors,
            mode=args.mode,
            dither=args.dither,
            alpha_threshold=args.alpha_threshold,
            preserve_alpha=args.preserve_alpha,
            filter=args.filter,
            atlas_path=args.atlas,
        )
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
        OverflowError,
        cv2.error,
    ) as e:
        parser.exit(1, f"Pixelate failed: {e}\n")
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for key in ("before", "after"):
            print(key, summary(result[key]), "visible RGB", result[key]["paletteSize"])
        for message in result["warnings"]:
            print("Warning", message)


if __name__ == "__main__":
    main()
