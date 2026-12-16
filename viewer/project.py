"""Generate a disposable Creator 3.8.8 project from a validated asset."""

import argparse
import base64
import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path

from core import atlas, spine, validation

VERSION = "3.8.8"
HERE = Path(__file__).resolve().parent
DEST = HERE.parent / "build" / "Creator"


def creator_home():
    if os.environ.get("COCOS_HOME"):
        return Path(os.environ["COCOS_HOME"])
    exe = shutil.which("CocosCreator")
    if exe:
        return Path(exe).parent
    if os.getenv("ProgramData"):
        standard = Path(os.environ["ProgramData"]) / "cocos" / "editors" / "Creator" / VERSION
        if standard.is_dir():
            return standard
    raise FileNotFoundError("Set COCOS_HOME to the folder containing CocosCreator.exe and resources")


def save(f, data):
    f.parent.mkdir(exist_ok=True, parents=True)
    f.write_text(json.dumps(data, indent=2), encoding="utf8")


def playback_config(path, profile):
    data = spine.load(path)
    validation.validate(data, path.with_suffix(".atlas"))
    animations = data["animations"]
    if not animations:
        raise ValueError("No animations to preview")
    meta = data["skeleton"]
    width, height = profile.get("width", 1280), profile.get("height", 720)
    if width <= 100 or height <= 190 or profile.get("fps", 30) <= 0:
        raise ValueError("Check the viewport dimensions and frame rate")
    scale = profile.get(
        "scale",
        min(
            (width - 100) / max(1, meta.get("width", width)),
            (height - 190) / max(1, meta.get("height", height)),
        ),
    )
    clips = profile.get("order", list(animations))
    loops = profile.get("loops", [])
    if set(clips) != set(animations) or len(clips) != len(animations) or not set(loops) <= set(clips):
        raise ValueError("Check profile order/loops against the clip names")
    attachments = [
        (slot, a)
        for skin in data.get("skins", [])
        for slot, entries in skin.get("attachments", {}).items()
        for a in entries.values()
    ]
    events = data.get("events", {})
    return dict(
        width=width,
        height=height,
        scale=scale,
        resource=path.stem,
        title=profile.get("title", path.stem),
        clips=clips,
        loops=loops,
        x=profile.get("x", -scale * (meta.get("x", 0) + meta.get("width", 0) / 2)),
        y=profile.get("y", 20 - scale * (meta.get("y", 0) + meta.get("height", 0) / 2)),
        shots=profile.get("shots", {}),
        fps=profile.get("fps", 30),
        meshes=sorted({slot for slot, a in attachments if a.get("type") == "mesh"}),
        slots=[s["name"] for s in data.get("slots", []) if not s.get("attachment")],
        ik=[[c["bones"][-1], c["target"]] for c in data.get("ik", [])],
        ikTolerance=profile.get("ikTolerance"),
        events={
            n: [
                [e["name"], e.get("time", 0), e.get("int", events[e["name"]].get("int", 0))]
                for e in anim.get("events", [])
            ]
            for n, anim in animations.items()
        },
    )


def create(path, profile, home, dest=DEST):
    config = playback_config(path, profile)
    width, height = config["width"], config["height"]
    res = home / "resources"
    assets = dest / "assets"
    output = assets / "resources"
    marker = dest / ".factory.json"
    if dest.exists() and not marker.is_file():
        raise ValueError(f"Refusing to replace an unmanaged project in {dest}")
    if not marker.exists():
        save(marker, dict(project=str(uuid.uuid4()), scene=str(uuid.uuid4()), script=str(uuid.uuid4())))
    ids = json.loads(marker.read_text())
    sceneid, scriptid = ids["scene"], ids["script"]
    save(
        dest / "package.json",
        dict(name="SpinePreview", uuid=ids["project"], creator={"version": VERSION}),
    )
    template = res / "templates/empty-2d"
    settings = dest / "settings/v2/packages"
    settings.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(template / "settings/v2/packages/engine.json", settings / "engine.json")
    shutil.copyfile(template / "tsconfig.json", dest / "tsconfig.json")
    save(
        settings / "project.json",
        {
            "__version__": "1.0.6",
            "general": {
                "designResolution": {
                    "width": width,
                    "height": height,
                    "fitWidth": False,
                    "fitHeight": True,
                }
            },
        },
    )
    save(
        assets / "Lab.ts.meta",
        dict(
            ver="4.0.24",
            importer="typescript",
            imported=True,
            uuid=scriptid,
            files=[],
            subMetas={},
            userData={},
        ),
    )
    save(
        assets / "Preview.scene.meta",
        dict(
            ver="1.1.27",
            importer="scene",
            imported=True,
            uuid=sceneid,
            files=[".json"],
            subMetas={},
            userData={},
        ),
    )
    scene = json.loads(
        (res / "resources/3d/engine/editor/assets/default_file_content/scene/scene-2d.scene").read_text(
            encoding="utf8"
        )
    )
    scene[0]["_name"] = scene[1]["_name"] = "Preview"
    scene[1]["_id"] = sceneid
    scene[2]["_lpos"].update(x=width / 2, y=height / 2)
    scene[4]["_color"].update(r=39, g=35, b=55)
    scene[5]["_contentSize"].update(width=width, height=height)
    h = scriptid.replace("-", "")
    component = h[:5] + base64.b64encode(bytes.fromhex("000" + h[5:])).decode()[2:]
    scene[2]["_components"].append({"__id__": len(scene)})
    scene.append(
        dict(
            __type__=component,
            _name="",
            _objFlags=0,
            node={"__id__": 2},
            _enabled=True,
            __prefab=None,
            _id="afYMuN3zlBqX5XJukrdo0k",
        )
    )
    save(assets / "Preview.scene", scene)
    output.mkdir(parents=True, exist_ok=True)
    atlas_file = path.with_suffix(".atlas")
    for src in [path, atlas_file, *(path.parent / page.name for page in atlas.read(atlas_file))]:
        target = output / src.resolve().relative_to(path.parent.resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
        if src.read_bytes() != target.read_bytes():
            raise OSError(target)
    shutil.copyfile(HERE / "Lab.ts", assets / "Lab.ts")
    (assets / "Settings.ts").write_text(
        "export const config = " + json.dumps(config, indent=2) + ";\n", encoding="utf8"
    )
    save(dest.parent / "playback.json", config)
    print(f"Preview project: {dest}")
    return sceneid


def build(home, sceneid, dest=DEST):
    log = dest.parent / "creator.log"
    exe = home / ("CocosCreator.exe" if os.name == "nt" else "CocosCreator")
    env = os.environ.copy()
    env.pop("ELECTRON_RUN_AS_NODE", None)
    command = [exe, "--project", dest, "--build", f"platform=web-desktop;startScene={sceneid}"]
    with log.open("wb") as out:
        result = subprocess.run(
            command,
            env=env,
            stdout=out,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    print(f"Creator exit {result.returncode}, see {log}")
    if result.returncode not in (0, 36) or not (dest / "build/web-desktop/index.html").is_file():
        raise RuntimeError("Creator build failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset", type=Path)
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    home = creator_home()
    scene = create(
        args.asset.resolve(),
        json.loads(args.profile.read_text(encoding="utf8")) if args.profile else {},
        home,
    )
    if args.build:
        build(home, scene)
