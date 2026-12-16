"""From the SDK root run python -B projects/frost-troll/src/generate.py v01."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parents[1]
SDK=HERE.parents[1]
sys.path.insert(0,str(SDK))
from core import atlas, spine, validation
from core.drawing import prepare
from paint import Plate
from bust import ridge, face
from arms import arms
from legs import legs
from impact import impact
import motion
import rig


def dump(file,data):
    file.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version",help="Fresh output directory, for example v01")
    name=parser.parse_args().version
    if not re.fullmatch(r"[a-zA-Z0-9_-]+",name):
        parser.error("Use a simple version label")
    prefix="frost-troll"
    out=HERE/"export"/name
    raw=HERE/"parts"/name
    qa=HERE/"qa"/name
    if any(d.exists() for d in [out,raw,qa]):
        raise FileExistsError("Choose a fresh version, existing outputs are read-only")
    start=datetime.now().astimezone().isoformat()
    clock=time.perf_counter()
    art=Plate(scale=4)
    for design in (ridge,face,arms,legs,impact):
        design(art)
    data=spine.clean(motion.animate(rig.build(art.rects)))
    validation.validate(data)
    for folder in (raw,out,qa):
        folder.mkdir(parents=True)
    dump(raw/"rects.json",art.rects)
    dump(raw/"anchors.json",{b["name"]:b for b in data["bones"]})
    raster=art.rasterize(raw)
    parts={}
    borders={}
    for key,(x,y,w,h) in art.rects.items():
        img=raster[key]
        left,top,right,bottom=img.getchannel("A").getbbox()
        borders[key]=min(left,top,img.width-right,img.height-bottom)/art.scale
        parts[key]=prepare(img,(w*2,h*2),bleed=4)
    page,image=atlas.pack(parts,prefix+".png",limit=(2048,2048),margin=6,extrusion=4)
    image.save(out/page.name)
    classic=out/(prefix+".atlas")
    doc=out/(prefix+".json")
    atlas.write(classic,[page])
    validation.validate(data,classic)
    spine.save(doc,data)
    stats=validation.check(doc)
    for tool,opts in [("check",[]),("inspect",["--json"])]:
        result=subprocess.run([sys.executable,"-B","-m","toolkit."+tool,
                               str(doc.relative_to(SDK)),*opts],cwd=SDK,check=True,capture_output=True)
        (qa/(tool+".json")).write_bytes(result.stdout)
    sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    record=dict(start=start,seconds=round(time.perf_counter()-clock,3),page=image.size,
        pixelsPerUnit=2,supersampling=art.scale,bleed=4,margin=6,extrusion=4,
        minPaddingByPart=borders,attackContact=[motion.POINT,0],stats=stats,
        files={f.name:sha(f) for f in sorted(out.iterdir())},
        generator={f.name:sha(f) for f in sorted((HERE/"src").glob("*.py"))
                   if f.name in {"generate.py","paint.py","arms.py","bust.py","legs.py",
                                 "impact.py","rig.py","motion.py"}})
    dump(qa/"generation.json",record)
    print(json.dumps(record,indent=2))


if __name__=="__main__":
    main()
