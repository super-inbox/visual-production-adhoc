"""python run.py DATASET [--live] to verify or generate missing cells."""
from pathlib import Path
import csv, sys, json, hashlib, time, concurrent.futures, io
from PIL import Image

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parents[2] / "production"))
from pipeline import generate, save, sha

IMAGES = D.parents[2] / "docs/cloth-ab/images"
A = "请根据这张照片，提取主角实际穿戴且可见的全部服装、鞋袜和穿戴配饰，生成一张白底商品平铺合集。每种单品只出现一次，成对物件放在一起，各件分开不重叠。忠实保留可见的款式、颜色、图案和材质。不要添加没有图像依据的物件。只展示商品，不要人物、身体、模特、场景、手持道具、标注或标题。只返回一张图。"
B = (
    A
    + " 生成前先按头颈、上身、手腕、下身、脚部逐区定位穿戴物，再区分内外层和衣服自带的装饰。把每个可见物件对应到一个摆放区域，逐件核对是否漏掉、重复或凭空添加。不要输出分析。"
)


def rank(i):
    return hashlib.sha256(("cloth-ab-20261229/" + i).encode()).hexdigest()


data = list(csv.DictReader((D.parent / "screen.csv").open()))
samples = [
    i
    for band in ["L1-L2", "L2-L3", "L3-L4"]
    for i in sorted(
        [r["outfit_id"] for r in data if r["screening_only"] == band], key=rank
    )[:5]
]


def run(job):
    j, g, n = job
    i = samples[j]
    p = Path(sys.argv[1]) / "work" / i / "src_person_crop.jpg"
    key = f"{j+1:02}-{g}{n}"
    receipt = D / "out" / (key + ".json")
    task = dict(
        engine="gemini-nano-banana-3",
        instruction=A if g == "A" else B,
        outfit_id=i,
        input_sha256=sha(p),
    )
    if receipt.exists():
        r = json.loads(receipt.read_text())
        assert r["request"] == task and sha(IMAGES / r["file"]) == r["sha256"]
        with Image.open(IMAGES / r["file"]) as im:
            im.load()
        return
    if "--live" not in sys.argv:
        raise ValueError(key)
    start = time.monotonic()
    try:
        b, u = generate(task, [p])
        im = Image.open(io.BytesIO(b))
        im.load()
        out = (
            IMAGES
            / receipt.with_suffix({"JPEG": ".jpg", "PNG": ".png"}[im.format]).name
        )
        out.write_bytes(b)
        save(
            receipt,
            dict(
                request=task,
                sha256=sha(out),
                file=out.name,
                seconds=round(time.monotonic() - start, 2),
                size=im.size,
                usage=u,
            ),
        )
        print(key, im.size, flush=True)
    except Exception as e:
        print(key, type(e).__name__, getattr(e, "code", ""), flush=True)
        raise


if __name__ == "__main__":
    IMAGES.mkdir(parents=True, exist_ok=True)
    (D / "out").mkdir(exist_ok=True)
    jobs = [
        (j, g, n)
        for n in (1, 2, 3)
        for a in range(5)
        for j in [a, a + 5, a + 10]
        for g in ("AB" if (n + j) % 2 else "BA")
    ]
    run(jobs[0])
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        list(pool.map(run, jobs[1:]))
    print("verified", len(jobs))
