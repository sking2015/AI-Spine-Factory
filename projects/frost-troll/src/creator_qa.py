"""Invoke the SDK viewer in a private staging tree. No SDK build path is shared."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

PROJECT=Path(__file__).resolve().parents[1]
SDK=PROJECT.parents[1]
sys.path.insert(0,str(SDK))
from viewer import project


def execute():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("--video",action="store_true")
    parser.add_argument("--resume",action="store_true",help="Resume only an identical staged build")
    args=parser.parse_args()
    if not re.fullmatch("[a-zA-Z0-9_-]+",args.version):
        parser.error("Invalid directory name")
    asset=PROJECT/"export"/args.version/"frost-troll.json"
    profile=json.loads((PROJECT/"config/preview.json").read_text(encoding="utf8"))
    dest=PROJECT/"qa"/args.version/"creator"
    stage=PROJECT/"build"/args.version
    build=stage/"build"
    engine=build/"Creator"
    capture=build/"capture"
    home=project.creator_home()
    print(home,flush=True)
    env=os.environ.copy()
    env.pop("CREATOR_PREVIEW",None)
    inputs=[*sorted(asset.parent.iterdir()),PROJECT/"config/preview.json",
            SDK/"viewer/capture.mjs",SDK/"viewer/Lab.ts",SDK/"viewer/project.py",SDK/"core/browser.mjs"]
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    started=time.perf_counter()
    if args.resume:
        record=json.loads((dest/"run.json").read_text(encoding="utf8"))
        if hashes!=record["inputs"] or not (engine/"build/web-desktop/index.html").is_file():
            raise RuntimeError("Choose a new build version")
    else:
        if stage.exists() or dest.exists():
            raise FileExistsError("Refusing to replace earlier QA. Use --resume for a matching build.")
        stage.mkdir(parents=True)
        dest.mkdir(parents=True)
        for name in ("viewer/capture.mjs","core/browser.mjs"):
            (stage/name).parent.mkdir()
            shutil.copyfile(SDK/name,stage/name)
        record={"start":datetime.now().astimezone().isoformat(),"inputs":hashes,
                "creator":project.VERSION,"target":"web-desktop","seconds":{}}
        scene=project.create(asset,profile,home,dest=engine)
        shutil.copyfile(build/"playback.json",dest/"playback.json")
        project.build(home,scene,dest=engine)
        record["seconds"]["build"]=round(time.perf_counter()-started,3)
        project.save(dest/"run.json",record)
    for mode in ["play","sample"]+(["video"] if args.video else []):
        if mode in record["seconds"]:
            continue
        print("Capture",mode,flush=True)
        now=time.perf_counter()
        result=subprocess.run(["node",stage/"viewer/capture.mjs",mode],env=env,cwd=SDK,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (dest/(mode+".log")).write_bytes(result.stdout)
        print(result.stdout.decode("utf8",errors="replace"),flush=True)
        if (capture/"console.log").exists():
            shutil.copyfile(capture/"console.log",dest/(mode+"-console.log"))
        result.check_returncode()
        shutil.copyfile(capture/(mode+".json"),dest/(mode+".json"))
        if mode=="sample":
            for src in capture.glob("*.png"):
                shutil.copyfile(src,dest/src.name)
        if mode=="video":
            shutil.copyfile(capture/"preview.mp4",dest/"preview.mp4")
        record["seconds"][mode]=round(time.perf_counter()-now,3)
        record["lastComplete"]=datetime.now().astimezone().isoformat()
        project.save(dest/"run.json",record)
    print(record["seconds"])


if __name__=="__main__":
    execute()
