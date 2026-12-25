"""Build a standalone inspection page from verified images."""
from pathlib import Path
import base64, json

D = Path(__file__).resolve().parent


def inline(p):
    return (
        "data:image/"
        + ("png" if p.suffix == ".png" else "jpeg")
        + ";base64,"
        + base64.b64encode(p.read_bytes()).decode()
    )


rows = json.loads((D / "metrics.json").read_text())
for r in rows:
    p = D / r["file"]
    if not p.exists():
        p = D.parent / "outputs" / r["file"]
    r["src"] = inline(p)
    if r["id"].startswith("L"):
        r["raw"] = inline(D / (r["id"] + ".jpg"))
site = (D / "template.html").read_text().replace("/*DATA*/", json.dumps(rows))
(D.parents[2] / "docs/s05/index.html").write_text(site)
