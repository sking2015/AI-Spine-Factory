"""Regenerate in a private location and record byte comparisons with an export."""
import argparse
from pathlib import Path
import re
import sys
import tempfile
import json
import hashlib

import generate


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("version")
    label=ap.parse_args().version
    if not re.fullmatch("[a-zA-Z0-9_-]+",label):
        ap.error("Invalid label")
    project=generate.HERE
    qa=project/"qa"/label
    before=json.loads((qa/"generation.json").read_text())
    parent=project/"build"
    parent.mkdir(exist_ok=True)
    def digest(file):
        return hashlib.sha256(file.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(dir=parent,prefix="reproduce-") as tmp:
        generate.HERE=Path(tmp)
        sys.argv=[str(Path(__file__).with_name("generate.py")),label]
        generate.main()
        record=json.loads((generate.HERE/"qa"/label/"generation.json").read_text())
        source={name:digest(project/"src"/name) for name in before["generator"]}
        export={name:digest(project/"export"/label/name) for name in before["files"]}
        report={"version":label,"seconds":record["seconds"],"started":record["start"],
                "sourceMatches":source==before["generator"],
                "allThreeIdentical":before["files"]==record["files"]==export,
                "recorded":before["files"],"onDisk":export,"reproduction":record["files"]}
        print(report)
        if not (report["sourceMatches"] and report["allThreeIdentical"]):
            raise RuntimeError("Hash mismatch")
        dest=qa/"reproduction.json"
        if not dest.exists():
            generate.dump(dest,report)


if __name__=="__main__":
    main()
