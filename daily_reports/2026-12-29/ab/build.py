"""Build Pages using published generation receipts, reviewer decisions and reference links."""
import json, csv, hashlib, collections
from pathlib import Path

D = Path(__file__).resolve().parent
P = D.parents[2] / "docs/cloth-ab"
cases = json.loads((D / "cases.json").read_text())


def order(j):
    return sorted(
        [f"{j:02}-{g}{n}" for g in "AB" for n in "123"],
        key=lambda k: hashlib.sha256(("mask-" + k).encode()).hexdigest(),
    )


reviews = json.loads((D / "review.json").read_text())
rows = []
for j, t in enumerate(cases, 1):
    t["rows"] = []
    for k, (miss, extra, detail, note) in zip(order(j), reviews[t["id"]]):
        r = json.loads((D / "out" / (k + ".json")).read_text())
        image = P / "images" / r["file"]
        assert (
            r["request"]["outfit_id"] == t["outfit"]
            and hashlib.sha256(image.read_bytes()).hexdigest() == r["sha256"]
        )
        verdict = "失败" if miss or extra or detail else "通过"
        rows.append(
            dict(
                id=k,
                band=t["band"],
                outfit_id=t["outfit"],
                group=k[3],
                expected=len(t["items"]),
                missing=miss,
                extra=extra,
                detail=detail,
                passed=int(verdict == "通过"),
                note=note,
            )
        )
        t["rows"].append(dict(id=k, file=r["file"], note=verdict + " " + note))
assert len(rows) == len(set(r["id"] for r in rows)) == 90
with (D / "scores.csv").open("w") as fp:
    w = csv.DictWriter(fp, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(sorted(rows, key=lambda x: x["id"]))
bad = []
records = list(csv.DictReader((D / "hallucinations.csv").open()))
for j in [3, 0, 2, 9, 10, 6]:
    r = records[j]
    bad.append(
        dict(
            name=r["desc_zh"],
            clean=r["clean"] == "True",
            reason=r["reason_zh"],
            src=r["input"],
            item=r["product"],
            url=r["input"].split("/work/")[0] + "/mapping/" + r["outfit_id"] + ".json",
        )
    )
(P / "data.js").write_text(
    "const data=" + json.dumps(dict(cases=cases, bad=bad), ensure_ascii=False) + ";\n"
)
for band in dict.fromkeys([r["band"] for r in rows] + ["all"]):
    for g in "AB":
        sub = [r for r in rows if r["group"] == g and band in ("all", r["band"])]
        print(
            band,
            g,
            *[
                sum(r[key] for r in sub)
                for key in ["expected", "missing", "extra", "detail", "passed"]
            ],
            sum(r["extra"] > 0 for r in sub),
        )
for t in cases:
    print(
        t["id"],
        *[
            sum(
                r["passed"]
                for r in rows
                if r["group"] == g and r["outfit_id"] == t["outfit"]
            )
            for g in "AB"
        ],
    )
