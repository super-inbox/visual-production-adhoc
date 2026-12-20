"""Evidence checks and a portable, offline, per-stage human review."""
import base64
import json
from pathlib import Path
import numpy as np
from PIL import Image


def delta(a, b, box):
    x, y, r, s = box
    w, h = a.size
    rect = (round(w * x), round(h * y), round(w * r), round(h * s))
    diff = np.asarray(a.crop(rect), dtype=float) - np.asarray(b.crop(rect), dtype=float)
    return round(float(np.abs(diff).mean()), 3)


def audit(root, paths):
    tasks = json.loads((root / "tasks.json").read_text())["tasks"]
    results = []
    pictures = {}
    for role, path in paths.items():
        with Image.open(path) as im:
            pictures[role] = (
                "data:"
                + Image.MIME[im.format]
                + ";base64,"
                + base64.b64encode(path.read_bytes()).decode()
            )
    for task in tasks:
        name = task["id"]
        receipt = json.loads((root / (name + ".json")).read_text())
        before = Image.open(paths[task["inputs"][0]]).convert("RGB")
        after = Image.open(paths[name]).convert("RGB")
        checks = {"size_matches_record": list(after.size) == receipt["size"]}
        stats = {}
        if name == "poster":
            box = receipt["usage"]["photo_box"]
            checks["canvas"] = list(after.size) == task["instruction"]["size"]
            checks["exact_photo"] = (
                after.crop(box).size == before.size
                and after.crop(box).tobytes() == before.tobytes()
            )
        else:
            checks["aspect"] = (
                abs(after.width * before.height / (before.width * after.height) - 1)
                < 0.01
            )
            if name != "tryon":
                checks["same_grid"] = before.size == after.size
            aligned = before.resize(after.size, Image.Resampling.LANCZOS)
            checks["changed"] = aligned.tobytes() != after.tobytes()
            stats = {
                "center_rgb_mae": delta(aligned, after, (0.42, 0.36, 0.58, 0.54)),
                "left_rgb_mae": delta(aligned, after, (0.03, 0.16, 0.25, 0.65)),
            }
        results.append(
            dict(
                id=name,
                checks=checks,
                diagnostics=stats,
                size=after.size,
                seconds=receipt["seconds"],
                sha256=receipt["sha256"],
                status="review_required" if all(checks.values()) else "technical_fail",
            )
        )
    (root / "audit.json").write_text(json.dumps(results, indent=2) + "\n")
    template = Path(__file__).with_name("sheet.html").read_text()
    payload = json.dumps(
        dict(results=results, images=pictures, tasks=tasks), ensure_ascii=False
    ).replace("<", "\\u003c")
    (root / "inspection.html").write_text(template.replace("__PAYLOAD__", payload))
    if any(r["status"] == "technical_fail" for r in results):
        raise ValueError("Technical gate failed, inspect audit.json")
