"""Stateless loopback API. Only a validated bundle crosses the request boundary."""

import io
import json
import re
import secrets
import tempfile
import threading
import zipfile
from pathlib import Path, PureWindowsPath
from typing import Literal

import numpy as np
from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.datastructures import UploadFile
from starlette.middleware.trustedhost import TrustedHostMiddleware

from core import atlas, spine
from core.validation import require
from toolkit.inspect import inspect
from toolkit.pixelate import _count, _visible, pixelate
from toolkit.resize import _geometry, _tiles, resize
from workbench.lifecycle import PORT, identity

HERE = Path(__file__).resolve().parent
SAMPLE = HERE.parent / "examples/cerberus/reference/s11"
MIB = 1024**2
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
worker = threading.Lock()


class Recipe(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    resize: bool = False
    mode: Literal["asset", "texture"] = "asset"
    percent: float = Field(default=50, ge=1, le=200)
    filter: Literal["lanczos", "nearest"] = "lanczos"
    pixel: bool = False
    block: int = Field(default=4, ge=1, le=256)
    colors: int | None = Field(default=32, ge=2, le=256)
    output: Literal["preserve", "compact"] = "compact"
    dither: bool = False
    alpha: Literal["default", "preserve", "threshold"] = "default"
    threshold: int = Field(default=128, ge=1, le=255)
    sampling: Literal["nearest", "linear"] = "nearest"


def file_name(name):
    require(
        isinstance(name, str)
        and 0 < len(name) <= 160
        and not re.search(r'[\\/:*?"<>|\x00-\x1f]', name)
        and name.strip(" .") == name
        and not PureWindowsPath(name).is_reserved(),
        "文件名含路径、保留名称或非法字符",
    )
    require(Path(name).suffix in (".json", ".atlas", ".png"), "仅支持 .json、.atlas、.png 文件")
    return name


def save(source, uploads):
    if uploads is None:
        uploads = [
            (p.name, p.read_bytes())
            for p in SAMPLE.glob("cerberus.*")
            if p.suffix in (".json", ".atlas", ".png")
        ]
    for name, content in uploads:
        dest = source / file_name(name)
        require(not dest.exists(), f"重复文件 {name}")
        require(
            len(content) <= {".json": 8, ".atlas": 1, ".png": 24}[dest.suffix] * MIB,
            f"{name} 超过大小限制",
        )
        dest.write_bytes(content)
    docs = list(source.glob("*.json"))
    sheets = list(source.glob("*.atlas"))
    require(len(docs) == len(sheets) == 1, "请同时选择一个 JSON、一个 Atlas 和全部 PNG")
    return docs[0], sheets[0]


def validate_bundle(doc, sheet, scale):
    pages = atlas.read(sheet)
    require(len(pages) <= 12 and sum(len(p.regions) for p in pages) <= 1024, "最多 12 页、1024 个区域")
    pixels = area = 0
    names = set()
    for p in pages:
        name = file_name(p.name)
        require(name.endswith(".png") and name not in names, f"重复或非 PNG 图集页 {name}")
        names.add(name)
        file = doc.parent / name
        require(file.is_file(), f"缺少 Atlas 引用的纹理 {name}")
        with Image.open(file, formats=["PNG"]) as im:
            pixels += im.width * im.height
            require(
                max(im.size) * scale <= 8192 and pixels * scale**2 <= 16 * MIB,
                "图集超过 8192 边长或 16 M 像素限制",
            )
        for region in p.regions:
            require(
                "orig" in region.fields and "size" in region.fields and "xy" in region.fields,
                f"{region.name} 需使用 Spine 3.8 经典 Atlas",
            )
            for key in ("orig", "size"):
                w, h = atlas.pair(region.fields[key])
                require(min(w, h) > 0 and max(w, h) * scale <= 8192, "区域尺寸超出范围")
                if key == "orig":
                    area += w * h
                    require(area * scale**2 <= 20 * MIB, "还原裁边后超过 20 M 像素")
    require(names == {f.name for f in doc.parent.glob("*.png")}, "存在未被 Atlas 引用的 PNG")
    info = inspect(doc, sheet)
    _geometry(spine.load(doc), 1)
    for p in pages:
        _tiles(p, doc.parent / p.name, 1)
    return info


def palette_count(doc, sheet):
    pages = atlas.read(sheet)
    samples = []
    for p in pages:
        with Image.open(doc.parent / p.name) as image:
            rgba = image.convert("RGBA")
            samples.extend(_visible(np.asarray(region.crop(rgba))) for region in p.regions)
    return _count(samples)


def process(uploads, recipe):
    with tempfile.TemporaryDirectory(prefix="spine-work-") as tmp:
        root = Path(tmp)
        source = root / "source"
        source.mkdir()
        doc, sheet = save(source, uploads)
        scale = recipe.percent / 100 if recipe.resize else 1
        stats = validate_bundle(doc, sheet, max(1, scale))
        warnings = []
        if recipe.resize:
            stats = resize(
                doc,
                scale,
                recipe.mode,
                root / "resize",
                filter=recipe.filter,
                atlas_path=sheet,
                max_page_pixels=16 * MIB,
            )["after"]
            doc = root / "resize" / doc.name
            sheet = doc.with_suffix(".atlas")
        if recipe.pixel:
            result = pixelate(
                doc,
                root / "pixel",
                block=recipe.block,
                colors=recipe.colors,
                mode=recipe.output,
                dither=recipe.dither,
                alpha_threshold=recipe.threshold if recipe.alpha == "threshold" else None,
                preserve_alpha=recipe.alpha == "preserve",
                filter=recipe.sampling,
                atlas_path=sheet,
                max_page_pixels=16 * MIB,
            )
            stats, warnings = result["after"], result["warnings"]
            doc = root / "pixel" / doc.name
        else:
            stats["paletteSize"] = palette_count(doc, sheet)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for f in doc.parent.iterdir():
                archive.write(f, f.name)
            archive.writestr(
                "_manifest",
                json.dumps(
                    dict(stats=stats, recipe=recipe.model_dump(), warnings=warnings), allow_nan=False
                ),
            )
        return Response(
            buffer.getvalue(), media_type="application/zip", headers={"Cache-Control": "no-store"}
        )


@app.get("/api/status")
async def status(request: Request):
    instance = getattr(app.state, "instance", None)
    if not instance or request.headers.get("x-workbench") != "1":
        return Response(status_code=403)
    return JSONResponse(
        {"pid": instance["pid"], "identity": identity(instance)}, headers={"Cache-Control": "no-store"}
    )


@app.post("/api/{action}")
async def api(action: str, request: Request):
    def error(reason, code=400):
        return JSONResponse({"error": str(reason)}, status_code=code)

    origin = request.headers.get("origin")
    if (origin and origin != f"http://{request.headers['host']}") or request.headers.get(
        "x-workbench"
    ) != "1":
        return error("只允许本地工作台请求", 403)
    server = getattr(app.state, "server", None)
    if server and server.should_exit:
        return error("工作台正在关闭", 409)
    if action == "shutdown":
        host = request.headers["host"]
        browser = (
            host in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")
            and origin == f"http://{host}"
            and request.headers.get("sec-fetch-site") == "same-origin"
        )
        instance = getattr(app.state, "instance", None)
        if (
            not server
            or not instance
            or not request.client
            or request.client.host not in ("127.0.0.1", "::1")
        ):
            return error("仅允许本机工作台关闭服务", 403)
        cli = not origin and secrets.compare_digest(
            request.headers.get("x-workbench-key", "").encode(), instance["key"].encode()
        )
        if not browser and not cli:
            return error("请从本机工作台页面关闭服务", 403)
        # No await between the lock check and should_exit. New jobs are rejected above.
        if worker.locked():
            return error("正在处理资产，请完成后再关闭工作台", 409)
        server.should_exit = True
        return {"stopping": True}
    if action not in ("sample", "process"):
        return error("未知操作", 404)
    length = request.headers.get("content-length", "")
    if (
        len(length) > 12
        or not length.isdigit()
        or int(length) > 40 * MIB
        or "transfer-encoding" in request.headers
    ):
        return error("上传请求上限 40 MiB", 413)
    if not worker.acquire(False):
        return error("工作台正在处理其他任务，请稍后重试", 429)
    try:
        if action == "sample":
            return await run_in_threadpool(process, None, Recipe())
        if not request.headers.get("content-type", "").startswith("multipart/form-data"):
            return error("需要 multipart 文件上传")
        async with request.form(max_files=14, max_fields=1, max_part_size=4096) as form:
            recipe = Recipe.model_validate_json(form.get("recipe", "{}"))
            uploads = []
            for file in form.getlist("files"):
                require(isinstance(file, UploadFile), "无效上传")
                uploads.append((file_name(file.filename), await file.read()))
            return await run_in_threadpool(process, uploads, recipe)
    except ValidationError as e:
        first = e.errors()[0]
        return error(f"配方参数 {first['loc']} · {first['msg']}", 422)
    except (
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
        IndexError,
        OverflowError,
        RecursionError,
        Image.DecompressionBombError,
    ) as e:
        return error(f"资产或参数无效 · {e}")
    except OSError:
        return error("无法读取文件，请检查 PNG、文件名及可用空间")
    finally:
        worker.release()


app.mount("/", StaticFiles(directory=HERE / "dist", html=True, check_dir=False), name="ui")
