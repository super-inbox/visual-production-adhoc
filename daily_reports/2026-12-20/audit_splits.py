"""Run with a directory containing _work/ and polyvore/. Pillow needed for image checks."""
import argparse
from collections import Counter
from pathlib import Path
import csv
import re

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('root', type=Path)
parser.add_argument('--csv', type=Path, help='New review sheet (never overwrites)')
args = parser.parse_args()
source = (here.parent/'2026-12-11/preview_50_current_splits.html').read_text()
rows = []
errors = Counter()
for part in source.split('<div class="outfit-row" id="')[1:]:
    key = part.split('"')[0]
    paths = re.findall(r'<img src="([^"]+)"', part)
    labels = re.findall(r'<b>#\d+ ([^<]+)', part)
    count = int(re.search(r'共 (\d+) 件', part)[1])
    assert len(paths) == count+2 and len(labels) == count
    assert all(key in path for path in paths)
    problems = []
    for path in paths:
        file = args.root/path
        if not file.is_file():
            errors['missing'] += 1
            problems.append(path)
            continue
        from PIL import Image
        try:
            with Image.open(file) as im:
                im.load()
        except (OSError, ValueError):
            errors['invalid'] += 1
            problems.append(path)
    rows.append([key, count, ' '.join(labels), '|'.join(paths), '|'.join(problems), 'unreviewed', ''])
assert len(rows) == len(set(r[0] for r in rows)) == 50
print(len(rows), sum(r[1] for r in rows), Counter(r[1] for r in rows), errors)
if args.csv:
    with args.csv.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['outfit_id','items','categories','expected_files','unavailable','visual_review','reason'])
        writer.writerows(rows)
if errors:
    raise SystemExit(1)
