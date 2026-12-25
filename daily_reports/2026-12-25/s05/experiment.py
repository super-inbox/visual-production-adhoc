"""python experiment.py BENCHMARK [--live] [--repair]"""
import sys, json, time, io, subprocess, concurrent.futures
from pathlib import Path
from PIL import Image

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parents[2] / "production"))
from pipeline import generate, sha, save

O = D.parent / "outputs"


def read(p):
    return json.loads(p.read_text())


old = [read(O / f"cardigan-B{i}.json") for i in range(1, 4)]
base = old[0]["request"]
assert all(r["request"] == base and sha(O / r["file"]) == r["sha256"] for r in old)
inputs = [Path(sys.argv[1]) / x["path"] for x in base["inputs"]]
assert all(sha(p) == x["sha256"] for p, x in zip(inputs, base["inputs"]))


def run(name, request, paths):
    receipt = D / (name + ".json")
    if receipt.exists():
        record = read(receipt)
        if record["request"] != request or sha(D / record["file"]) != record["sha256"]:
            raise ValueError(name)
        return
    if "--live" not in sys.argv:
        raise ValueError("Missing " + name)
    start = time.monotonic()
    data, usage = generate(request, paths)
    im = Image.open(io.BytesIO(data))
    im.load()
    f = D / (name + {"JPEG": ".jpg", "PNG": ".png"}[im.format])
    f.write_bytes(data)
    save(
        receipt,
        dict(
            request=request,
            file=f.name,
            sha256=sha(f),
            seconds=round(time.monotonic() - start, 2),
            size=im.size,
            usage=usage,
        ),
    )
    print(name, im.size, flush=True)


with concurrent.futures.ThreadPoolExecutor(2) as pool:
    list(pool.map(lambda n: run(n, base, inputs), ["B4", "B5"]))

if "--repair" in sys.argv:
    source = O / "cardigan-B1.jpg"
    crop = D / "context.png"

    def magick(*args):
        subprocess.run(["magick", *args], check=True)

    if not crop.exists():
        magick(source, "-crop", "400x400+240+395", "+repage", "-strip", crop)
    prompt = "修复照片中白色针织开衫最下方的敞开缺口。将左右分开的两条罗纹下摆搭片拉到正中重叠，把右侧两颗黄色扣子分别穿进左侧两个扣眼并扣紧。最终下摆中央有且只有两颗黄色扣子，竖直排列在原门襟扣列正下方，下摆合为向下的尖角，无外露扣眼或三角开口，不露腰肤和内搭。保留上方门襟及已有扣数、衣服款式、腰带、人物、姿势、背景与构图。只有下摆允许变化，镜头不动，返回一张与输入同尺寸的照片。"

    def repair(name):
        p = crop if name.startswith("L") else source
        req = dict(
            engine=base["engine"],
            instruction=prompt,
            inputs=[
                dict(
                    path="context.png" if p == crop else "../outputs/" + p.name,
                    sha256=sha(p),
                )
            ],
        )
        run(name, req, [p])

    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        list(pool.map(repair, ["L1", "F1", "F2", "L2", "L3", "F3"]))
