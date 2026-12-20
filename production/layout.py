"""Compose a 4:5 lookbook page without resampling the photograph."""
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def font(name, size):
    folder = Path("/System/Library/Fonts/Supplemental")
    fallback = "DejaVuSerif.ttf" if name.startswith("Georgia") else "DejaVuSans.ttf"
    for candidate in (str(folder / (name + ".ttf")), fallback):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def poster(path, config):
    photo = Image.open(path).convert("RGB")
    w, h = config["size"]
    if photo.width > w - 100 or photo.height > h - 290:
        raise ValueError("Choose a larger canvas to preserve original pixels")
    canvas = Image.new("RGB", (w, h), "#f5efdf")
    draw = ImageDraw.Draw(canvas)
    x, y = (w - photo.width) // 2, h - photo.height - 110
    ink = "#42372b"

    def label(point, text, face, size, anchor="lt"):
        face = font(face, size)
        bounds = draw.textbbox(point, text, font=face, anchor=anchor)
        if min(bounds) < 0 or bounds[2] > w or bounds[3] > h:
            raise ValueError("Text exceeds canvas")
        draw.text(point, text, font=face, fill=ink, anchor=anchor)

    label((x, 44), config["collection"], "Arial Bold", 21)
    label((w - x, 44), config["caption"], "Arial", 21, "rt")
    draw.line((x, 84, w - x, 84), fill=ink, width=2)
    label((w // 2, 103), config["headline"], "Georgia Italic", min(119, y - 132), "mt")
    canvas.paste(photo, (x, y))
    draw.line((x, h - 78, w - x, h - 78), fill=ink, width=2)
    label((x, h - 57), "IVORY   /   BUTTER YELLOW", "Arial", 18)
    for i, color in enumerate(["#fffdf7", "#e4bb4c", "#9e8b68"]):
        left = w - x - 113 + 41 * i
        draw.rectangle((left, h - 58, left + 31, h - 37), fill=color, outline=ink)
    stream = BytesIO()
    canvas.save(stream, format="PNG")
    return stream.getvalue(), dict(photo_box=[x, y, x + photo.width, y + photo.height])
