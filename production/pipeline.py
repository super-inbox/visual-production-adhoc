"""Compile a role-based brief, execute one dependency chain, audit saved outputs."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import time
import urllib.request

from PIL import Image


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


CHAIN = [
    ("tryon", ["person", "garment"], "仅换上衣，保留原场景"),
    ("light", ["tryon"], "左上方暖光，白色面料不过曝"),
    ("scene", ["light"], "石灰岩庭院，主体边缘和投影自然"),
    ("poster", ["scene"], "标题与版式正确，照片内部像素不变"),
]


def prepare(source, root):
    spec = json.loads(source.read_text())
    root.mkdir(parents=True, exist_ok=False)
    assets = {}
    for role in ("person", "garment"):
        path = (source.parent / spec[role]).resolve()
        assets[role] = dict(
            path=os.path.relpath(path, root.resolve()), sha256=sha(path)
        )
    tasks = []
    for name, dependencies, target in CHAIN:
        tasks.append(
            dict(
                id=name,
                track="A" if name == "tryon" else "B",
                inputs=dependencies,
                instruction=spec[name],
                target=target,
                preserve=spec["invariants"],
                engine="layout" if name == "poster" else spec["model"],
            )
        )
    save(root / "tasks.json", dict(case=spec["case"], assets=assets, tasks=tasks))


def generate(task, paths):
    items = [dict(type="text", text=task["instruction"])]
    for path in paths:
        with Image.open(path) as im:
            mime = Image.MIME[im.format]
        items.append(
            dict(
                type="image",
                mime_type=mime,
                data=base64.b64encode(path.read_bytes()).decode(),
            )
        )
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/interactions",
        data=json.dumps(dict(model=task["engine"], input=items, store=False)).encode(),
        headers={
            "x-goog-api-key": os.environ["GEMINI_API_KEY"],
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.load(response)

    def images(node):
        if isinstance(node, list):
            for child in node:
                yield from images(child)
        elif isinstance(node, dict):
            if node.get("type") == "image" and node.get("data"):
                yield base64.b64decode(node["data"])
            for child in node.values():
                yield from images(child)

    outputs = list(images(result["steps"]))
    if result["status"] != "completed" or len(outputs) != 1:
        raise ValueError("Expected one completed image")
    return outputs[0], result.get("usage")


def process(root, live=False, limit=None):
    bundle = json.loads((root / "tasks.json").read_text())
    if [(t["id"], t["inputs"]) for t in bundle["tasks"]] != [
        (name, deps) for name, deps, _ in CHAIN
    ]:
        raise ValueError("Incomplete or reordered task chain")
    paths = {}
    for role, entry in bundle["assets"].items():
        path = root / entry["path"]
        if sha(path) != entry["sha256"]:
            raise ValueError("Source changed: " + role)
        paths[role] = path
    for task in bundle["tasks"]:
        name = task["id"]
        inputs = [paths[k] for k in task["inputs"]]
        binding = dict(task=task, hashes=[sha(p) for p in inputs])
        receipt = root / (name + ".json")
        if receipt.exists():
            record = json.loads(receipt.read_text())
            output = root / record["file"]
            if record["binding"] != binding or sha(output) != record["sha256"]:
                raise ValueError("Stale or corrupt result: " + name)
        else:
            if not live:
                raise ValueError("Missing receipt: " + name)
            start = time.monotonic()
            if task["engine"] == "layout":
                from layout import poster

                data, usage = poster(inputs[0], task["instruction"])
            else:
                data, usage = generate(task, inputs)
            im = Image.open(io.BytesIO(data))
            im.load()
            output = root / (name + {"PNG": ".png", "JPEG": ".jpg"}[im.format])
            output.write_bytes(data)
            save(
                receipt,
                dict(
                    binding=binding,
                    file=output.name,
                    sha256=sha(output),
                    size=im.size,
                    seconds=round(time.monotonic() - start, 2),
                    usage=usage,
                ),
            )
        paths[name] = output
        print(name, output.name, flush=True)
        if limit == name:
            return paths
    return paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "run", "audit"])
    parser.add_argument("root", type=Path)
    parser.add_argument(
        "--spec", type=Path, default=Path(__file__).with_name("cardigan.json")
    )
    parser.add_argument("--through", choices=["tryon", "light", "scene"])
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.spec, args.root)
    elif args.action == "run":
        process(args.root, True, args.through)
    else:
        from inspection import audit

        audit(args.root, process(args.root))
