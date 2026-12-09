"""Draw one card's front and back text to docs/card.png (README image). Needs Pillow; not used at runtime.

  python tools/card_image.py sorter K1
"""
import html
import json
import re
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
games = {g["id"]: g for g in json.loads((ROOT / "data" / "games.json").read_text(encoding="utf-8"))}
g = games[sys.argv[1]]
r = next(x for x in g["rules"] if x["id"] == sys.argv[2])


def font(size, bold=False):
    for name in (("cambriab.ttf" if bold else "cambria.ttc"), "DejaVuSerif.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


W, PAD = 1000, 40
blocks = [
    ("FRONT", None, None),
    (f"{g['title'].upper()}  ·  {r['id']}", font(18), (138, 109, 59)),
    ("Myth or fact?", font(22, True), (40, 40, 40)),
    (r["misconception"], font(28), (30, 30, 30)),
    ("BACK", None, None),
    ("Myth. What the game teaches:", font(22, True), (170, 51, 51)),
    (r["statement"], font(22), (30, 30, 30)),
    ("In the game: " + r.get("boundaryNote", ""), font(19), (85, 85, 85)),
    ("Source: " + re.sub(r"\s+", " ", r.get("sourceTitle") or r.get("source", "")), font(19), (85, 85, 85)),
]
lines, y = [], PAD
for text, f, col in blocks:
    if f is None:
        lines.append(("rule", y, text))
        y += 40
        continue
    width = int((W - 2 * PAD) / (f.size * 0.5))
    for ln in textwrap.wrap(html.unescape(text), width):
        lines.append((ln, y, f, col))
        y += int(f.size * 1.45)
    y += 14
img = Image.new("RGB", (W, y + PAD), (251, 248, 241))
d = ImageDraw.Draw(img)
for item in lines:
    if item[0] == "rule":
        d.line([(PAD, item[1] + 18), (W - PAD, item[1] + 18)], fill=(210, 200, 180), width=2)
        d.text((PAD, item[1]), item[2], fill=(150, 150, 150), font=font(14, True))
    else:
        d.text((PAD, item[1]), item[0], fill=item[3], font=item[2])
img.save(ROOT / "docs" / "card.png")
print("docs/card.png", img.size)

# before/after: the rule as Game-Anything stores it, next to the card made from it
raw = json.dumps({k: r[k] for k in ("id", "kind", "statement", "misconception") if k in r}, ensure_ascii=True, indent=1)  # consolas lacks some math glyphs
mono = ImageFont.truetype("consola.ttf", 17) if Path("C:/Windows/Fonts/consola.ttf").exists() else ImageFont.load_default()
jl = [w for ln in raw.splitlines() for w in (textwrap.wrap(ln, 52, subsequent_indent="   ") or [""])]
left = Image.new("RGB", (560, max(img.height, 60 + 22 * len(jl))), (30, 32, 38))
dl = ImageDraw.Draw(left)
dl.text((24, 18), f"games/{g['id']}/design/knowledge.json", fill=(150, 160, 170), font=mono)
for i, ln in enumerate(jl):
    dl.text((24, 56 + 22 * i), ln, fill=(220, 225, 230), font=mono)
pair = Image.new("RGB", (left.width + img.width, max(left.height, img.height)), (251, 248, 241))
pair.paste(left, (0, 0))
pair.paste(img, (left.width, 0))
pair.save(ROOT / "docs" / "before-after.png")
print("docs/before-after.png", pair.size)
