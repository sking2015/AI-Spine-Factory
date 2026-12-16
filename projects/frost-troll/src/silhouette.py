"""A small vector proof of setup spacing for the design gate, before runtime checks."""
import json
import re
import sys
from pathlib import Path
from generate import SDK, HERE
from core import spine, rigging, drawing

def proof(version):
    if not re.fullmatch("[A-Za-z0-9_-]+",version):
        raise ValueError(version)
    source=HERE/"parts"/version
    data=spine.load(HERE/"export"/version/"frost-troll.json")
    rects=json.loads((source/"rects.json").read_text())
    world=rigging.world_matrices(data["bones"])
    out=HERE/"qa"/version/"proof"
    body=[]
    for slot in data["slots"]:
        if "attachment" not in slot:
            continue
        name=slot["attachment"]
        att=data["skins"][0]["attachments"][slot["name"]][name]
        x,y,w,h=rects[name]
        a,b,c,d,tx,ty=world[slot["bone"]]
        sw,sh=att["width"]/w,att["height"]/h
        angle=att.get("rotation",0)
        part=(source/(name+".svg")).read_text()
        local=part[part.index(">")+1:part.rindex("</svg>")]
        local=local.replace('id="','id="'+slot["name"]+'_').replace("url(#","url(#"+slot["name"]+"_")
        body.append(f'<g transform="matrix({a} {-c} {-b} {d} {tx} {500-ty}) rotate({-angle}) scale({sw} {sh})">{local}</g>')
    vector='<g id="actor">'+"".join(body)+'</g>'
    def svg(w,h,inner):
        return f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" stroke-linecap="round" stroke-linejoin="round"><rect width="100%" height="100%" fill="#27263b"/>{inner}</svg>'
    drawing.rasterize({
        "construction":svg(1160,1100,'<g transform="translate(460 50) scale(2)">'+vector+'</g>'),
        "silhouette":svg(190,168,'<defs><mask id="cut"><g transform="translate(75 10) scale(.29)">'+vector+'</g></mask></defs><rect width="100%" height="100%" fill="#eefaff" mask="url(#cut)" style="mask-type:alpha"/>'.replace('<mask id="cut">','<mask id="cut" style="mask-type:alpha">'))},out)

if __name__=="__main__":
    proof(sys.argv[1])
