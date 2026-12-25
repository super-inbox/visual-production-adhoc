"""Offline assembly and measurement. Run after experiment.py --repair."""
import json, hashlib, subprocess
from pathlib import Path
from PIL import Image
import numpy as np

D = Path(__file__).resolve().parent
O = D.parent / "outputs"


def magick(*cmd):
    subprocess.run(["magick", *cmd], check=True)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rgb(p):
    return np.asarray(Image.open(p).convert("RGB"), dtype=np.int16)


src = O / "cardigan-B1.jpg"
before = rgb(src)
mask = D / "mask.png"
magick(
    "-size",
    "864x1157",
    "xc:black",
    "-fill",
    "white",
    "-draw",
    "polygon 333,649 387,640 421,653 443,653 495,640 528,652 524,735 475,752 369,752 334,729",
    "-blur",
    "0x4",
    "-depth",
    "8",
    "-strip",
    mask,
)
outside = np.asarray(Image.open(mask).convert("L")) == 0
records = []
for key in ["B1", "B2", "B3", "B4", "B5", "L1", "L2", "L3", "F1", "F2", "F3"]:
    p = (
        O / ("cardigan-" + key + ".json")
        if key in ["B1", "B2", "B3"]
        else D / (key + ".json")
    )
    r = json.loads(p.read_text())
    raw = p.parent / r["file"]
    assert sha(raw) == r["sha256"]
    out = raw
    if key.startswith("L"):
        out = D / (key + "-fixed.png")
        magick(
            src,
            "(",
            src,
            "(",
            raw,
            "-resize",
            "400x400!",
            ")",
            "-geometry",
            "+240+395",
            "-composite",
            ")",
            "-geometry",
            "+0+0",
            mask,
            "-composite",
            "-strip",
            out,
        )
    a = rgb(out)
    assert a.shape == before.shape
    diff = np.abs(a - before)[outside]
    n = int((diff.max(1) > 0).sum())
    if key.startswith("L"):
        assert n == 0
    records.append(
        dict(
            id=key,
            file=out.name,
            sha256=sha(out),
            seconds=r["seconds"],
            tokens=r["usage"]["total_tokens"],
            outside_pixels=int(outside.sum()),
            changed=n,
            mae=round(float(diff.mean()), 3),
        )
    )
    print(key, n, records[-1]["mae"])
(D / "metrics.json").write_text(json.dumps(records, indent=2) + "\n")
