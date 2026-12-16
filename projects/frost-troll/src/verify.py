"""Cross-check saved evidence against the exact bytes used by the engine."""
import argparse
from pathlib import Path
import hashlib
import json
import re

import cv2
import numpy as np

PROJECT=Path(__file__).resolve().parents[1]


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def require(test,reason):
    if not test:
        raise ValueError(reason)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    v=parser.parse_args().version
    if not re.fullmatch("[a-zA-Z0-9_-]+",v):
        parser.error("Invalid version")
    qa=PROJECT/"qa"/v
    cc=qa/"creator"
    doc=read(PROJECT/"export"/v/"frost-troll.json")
    run=read(cc/"run.json")
    repro=read(qa/"reproduction.json")
    generation=read(qa/"generation.json")
    for name,sha in generation["files"].items():
        actual=hashlib.sha256((PROJECT/"export"/v/name).read_bytes()).hexdigest()
        require(sha==run["inputs"][name]==actual==repro["reproduction"][name],name)
    profile=read(PROJECT/"config/preview.json")
    require(run["creator"]=="3.8.8" and doc["skeleton"]["spine"]=="3.8.99","Version")
    require(set(doc["animations"])==set(profile["order"]),"Actions")
    require(min(generation["minPaddingByPart"].values())>0,"Clipped part")
    metrics=read(qa/"review/metrics.json")
    require(abs(metrics["setup"]["height"]-500)<5,"Height")
    require(metrics["supportError"]<.005,"Stance")
    warnings=[]
    for clip,values in metrics["clips"].items():
        require(not values["flips"] and values["minArea"]>0 and values["maxIK"]<.001,clip)
        if clip in profile["loops"]:
            require(values["firstLastMatrixDelta"]<.001,clip+" seam")
        edge=values["lowestRigidEdge"]
        if edge["y"]<-.5:
            warnings.append({"action":clip,"belowFloor":edge})
    # Visible setup channels must return after attack. Unmounted chips can stay at rest anywhere.
    for name in ("idle","walk","attack","hit"):
        for bone,tracks in doc["animations"][name]["bones"].items():
            if name=="attack" and (bone.startswith("chip_") or bone in {"wave","eruption"}):
                continue
            for channel,keys in tracks.items():
                for field in ("angle","x","y"):
                    require(abs(keys[0].get(field,0)-keys[-1].get(field,0))<.001,
                            f"{name} {bone} {channel}")
    at=[e for e in metrics["contact"] if 24<=e["frame"]<=30]
    require(all(e["ice"] and abs(e["edgeY"])<.1 for e in at),"Contact")
    wb=read(qa/"review/interruptions.json")
    require(len(wb)==20 and all(r["before"] and not r["after"] for r in wb),"Workbench cuts")
    cuts=read(cc/"interruptions.json")
    require(cuts["total"]==40 and not cuts["transient"] and not cuts["failures"],"Creator cuts")
    result={}
    shots=0
    for mode in ["play","sample","video"]:
        clips=read(cc/(mode+".json"))
        require(list(clips)==profile["order"],mode)
        result[mode]={}
        for index,(name,clip) in enumerate(clips.items()):
            history=clip["history"]
            evt=[e for e in history if e[0]=="event"]
            require(len(evt)==int(name=="attack") and all(
                e[1:3]==["attack","attack_hit"] and abs(e[3]-.8)<.00001 and e[4]==1 for e in evt),name)
            require([e for e in history if e[0]=="complete"]==[
                ["complete",name,name in profile["loops"]]],name+" completion")
            samples=clip["samples"]
            require(all(p["meshes"]=={"tabard":77} for p in samples),name+" mesh")
            require(not samples[-1]["active"] and (name=="attack" or not any(p["active"] for p in samples)),name+" FX")
            if mode!="play" and name=="attack":
                require("ice" not in samples[23]["active"] and "ice" in samples[24]["active"]
                        and not samples[39]["active"],"FX timing")
            ik=max(p["ik"] for p in samples)
            require(ik<profile["ikTolerance"],"IK")
            result[mode][name]={"samples":len(samples),"maxIK":ik,"events":evt}
            if mode=="sample":
                for f in profile["shots"][name]:
                    file=cc/f"{index}-{name}-{f}.png"
                    require(file.is_file() and file.stat().st_size>10000,str(file))
                    shots+=1
    video=cv2.VideoCapture(str(cc/"preview.mp4"))
    fps=video.get(cv2.CAP_PROP_FPS)
    require(abs(fps-30)<.001,"Video rate")
    coverage=[]
    while True:
        ok,img=video.read()
        if not ok:
            break
        require(img.shape[:2]==(800,1280),"Video size")
        # Exclude the controls and text. H.264 slightly changes the flat background.
        pixels=img[87:700,120:1160].astype(np.int16)
        coverage.append(int((np.max(np.abs(pixels-pixels[0,0]),axis=2)>20).sum()))
    video.release()
    require(len(coverage)==264 and min(coverage)>15000,"Dropped or blank frame")
    report=dict(version=v,creator=result,shots=shots,videoFrames=len(coverage),fps=fps,
                minForegroundPixels=min(coverage),contactX=at[0]["wristX"],
                contactMaxOffset=max(abs(p["edgeY"]) for p in at),
                supportError=metrics["supportError"],height=metrics["setup"]["height"],
                interruptions={"workbench":len(wb),"creator":cuts["total"]},
                visualWarnings=warnings)
    print(json.dumps(report,indent=2))
    dest=qa/"verification.json"
    if not dest.exists():
        dest.write_text(json.dumps(report,indent=2),encoding="utf8")
    if warnings:
        print("Visual review required, see visualWarnings.")
        raise SystemExit(2)


if __name__=="__main__":
    main()
