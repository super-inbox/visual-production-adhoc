"""Use a Git checkout at REV with mapping/*.json hydrated via Git LFS."""
import re, csv, hashlib, json, subprocess, sys
from collections import Counter
from pathlib import Path

REV = "27c0c2831f229b1fd89c3534387eca13e84b0455"
root = Path(sys.argv[1])


def git(*args):
    return subprocess.check_output(["git", "-C", str(root), *args])


if git("rev-parse", "HEAD").decode().strip() != REV:
    raise ValueError("Check revision")
files = set(git("ls-tree", "-r", "--name-only", "HEAD").decode().splitlines())
rows = []
for key in sorted(k for k in files if k.startswith("mapping/") and k.endswith(".json")):
    i = Path(key).stem
    data = (root / key).read_bytes()
    if hashlib.sha256(data).hexdigest().encode() not in git("show", "HEAD:" + key):
        raise ValueError(key)
    d = json.loads(data)
    subs = d["sub_images"]
    orig = d["original_items"]
    ids = Counter(x["id"] for x in orig)
    names = Counter(x["file"] for x in subs)
    assert names == Counter(x["file"] for x in d["items"])
    assert all(f"items/{i}/{name}" in files for name in names)
    valid = [
        x
        for x in subs
        if x["clean"] and x["verdict"] == "real" and x["mapped_original"] in ids
    ]
    mapped = Counter(x["mapped_original"] for x in valid)
    flags = []
    if f"work/{i}/src_person_crop.jpg" not in files:
        flags.append("no_person")
    if len(valid) != len(subs):
        flags.append("invalid_item")
    if ids != mapped:
        flags.append("not_bijective")
    for k in ("duplicate_groups", "missing_originals", "vlm_missing_originals"):
        if d.get(k):
            flags.append(k)
    if (d.get("audit") or {}).get("to_delete"):
        flags.append("audit_delete")
    if (d.get("crosscheck") or {}).get("conflicts"):
        flags.append("conflict")
    if any(not x.get("desc_zh") for x in orig + subs):
        flags.append("missing_desc")
    n = len(subs)
    pool = "hold" if "no_person" in flags else "review" if flags else "pilot"
    descriptions = [
        " ".join([x.get("desc_zh") or "", x.get("position_zh") or ""]) for x in orig
    ]

    def hits(pattern):
        return sum(bool(re.search(pattern, x)) for x in descriptions)

    occluded = hits("遮|局部|部分|露出|露一|只露|仅露|截断|裁切|裁剪|不清")
    small = hits("耳环|耳饰|耳坠|耳钉|戒指|项链|发夹|手链|手环|手表|吊坠|颈链|发簪")
    detail = hits("印花|碎花|条纹|格纹|格子|刺绣|字母|字样|图案|蕾丝|亮片|镂空|薄纱|透视|褶皱|荷叶边")
    layers = hits("外搭|内搭|叠穿|罩衫|外套|开衫|披肩|外衫")
    score = (
        (0 if n <= 2 else 1 if n <= 4 else 2)
        + bool(occluded)
        + bool(small >= 2)
        + bool(detail)
        + bool(layers)
    )
    band = (
        "-"
        if flags
        else ("L1-L2" if score == 0 else "L2-L3" if score <= 2 else "L3-L4")
    )
    rows.append(
        dict(
            outfit_id=i,
            person=int("no_person" not in flags),
            images=n,
            originals=len(orig),
            clean_real_mapped=len(valid),
            pool=pool,
            occluded=occluded,
            small=small,
            detail=detail,
            layers=layers,
            screening_only=band,
            flags="|".join(flags),
        )
    )
with open("screen.csv", "w", newline="", encoding="utf-8") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
for pool in ["pilot", "review", "hold"]:
    a = [r for r in rows if r["pool"] == pool]
    print(
        pool,
        len(a),
        Counter(r["images"] for r in a),
        Counter(r["screening_only"] for r in a),
        sum(r["images"] for r in a),
        sum(r["clean_real_mapped"] for r in a),
    )
print(Counter(f for r in rows if r["person"] for f in r["flags"].split("|") if f))
