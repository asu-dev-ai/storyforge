"""Generate procedural asset pack for documentary_factory.

No external assets, no generative models. Outputs PNG/SVG/JSON assets.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


ROOT = Path(__file__).resolve().parent
TEXTURES = ROOT / "textures"
ICONS = ROOT / "icons"
MARKERS = ROOT / "markers"


def ensure_dirs() -> None:
    for p in [TEXTURES, ICONS, MARKERS]:
        p.mkdir(parents=True, exist_ok=True)


def save_png(img: Image.Image, path: Path) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "type": "png", "size": [img.size[0], img.size[1]]}


def save_svg(content: str, path: Path, size: tuple[int, int]) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "type": "svg", "size": [size[0], size[1]]}


def gen_textures(manifest: list[dict]) -> None:
    # Paper texture
    w, h = 512, 512
    img = Image.new("RGBA", (w, h), (244, 239, 230, 255))
    draw = ImageDraw.Draw(img)
    for y in range(0, h, 4):
        c = 236 + (y % 12)
        draw.line((0, y, w, y), fill=(c, c - 4, c - 10, 255))
    for i in range(2500):
        x = (i * 37) % w
        y = (i * 91) % h
        a = 18 + (i % 20)
        img.putpixel((x, y), (180, 170, 155, a))
    img = img.filter(ImageFilter.GaussianBlur(0.4))
    manifest.append({"name": "paper_texture", "category": "texture", **save_png(img, TEXTURES / "paper_texture.png")})

    # Grid blueprint
    img = Image.new("RGBA", (w, h), (20, 44, 78, 255))
    draw = ImageDraw.Draw(img)
    for x in range(0, w, 32):
        draw.line((x, 0, x, h), fill=(70, 120, 170, 90), width=1)
    for y in range(0, h, 32):
        draw.line((0, y, w, y), fill=(70, 120, 170, 90), width=1)
    for x in range(0, w, 128):
        draw.line((x, 0, x, h), fill=(120, 170, 220, 140), width=2)
    for y in range(0, h, 128):
        draw.line((0, y, w, y), fill=(120, 170, 220, 140), width=2)
    manifest.append({"name": "blueprint_grid", "category": "texture", **save_png(img, TEXTURES / "blueprint_grid.png")})

    # Film grain/noise pattern
    img = Image.new("RGBA", (w, h), (36, 36, 36, 255))
    px = img.load()
    for y in range(h):
        for x in range(w):
            v = 30 + ((x * 13 + y * 29 + (x * y) % 17) % 45)
            a = 255
            px[x, y] = (v, v, v, a)
    img = img.filter(ImageFilter.GaussianBlur(0.8))
    manifest.append({"name": "film_grain", "category": "texture", **save_png(img, TEXTURES / "film_grain.png")})

    # SVG diagonal stripes pattern
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
  <defs>
    <pattern id="stripes" patternUnits="userSpaceOnUse" width="32" height="32" patternTransform="rotate(45)">
      <rect width="32" height="32" fill="#f5efe6"/>
      <rect width="16" height="32" fill="#e6d8c3"/>
    </pattern>
  </defs>
  <rect width="256" height="256" fill="url(#stripes)"/>
</svg>
'''
    manifest.append({"name": "diagonal_stripes", "category": "texture", **save_svg(svg, TEXTURES / "diagonal_stripes.svg", (256, 256))})


def gen_icons(manifest: list[dict]) -> None:
    def new_icon(size=128):
        return Image.new("RGBA", (size, size), (0, 0, 0, 0)), ImageDraw.Draw(Image.new("RGBA", (size, size), (0, 0, 0, 0)))

    # Camera icon
    size = 128
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((14, 36, 114, 102), radius=12, fill=(52, 73, 94, 255), outline=(20, 30, 40, 255), width=3)
    d.rectangle((40, 24, 64, 36), fill=(52, 73, 94, 255), outline=(20, 30, 40, 255), width=2)
    d.ellipse((46, 52, 82, 88), fill=(236, 240, 241, 255), outline=(20, 30, 40, 255), width=3)
    d.ellipse((54, 60, 74, 80), fill=(52, 152, 219, 255))
    d.rounded_rectangle((92, 44, 106, 54), radius=3, fill=(231, 76, 60, 255))
    manifest.append({"name": "camera_icon", "category": "icon", **save_png(img, ICONS / "camera.png")})

    # Microphone
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rounded_rectangle((48, 14, 80, 74), radius=16, fill=(71, 85, 105, 255), outline=(30, 41, 59, 255), width=3)
    d.arc((34, 30, 94, 88), start=0, end=180, fill=(30, 41, 59, 255), width=5)
    d.line((64, 88, 64, 108), fill=(30, 41, 59, 255), width=5)
    d.line((44, 108, 84, 108), fill=(30, 41, 59, 255), width=5)
    manifest.append({"name": "microphone_icon", "category": "icon", **save_png(img, ICONS / "microphone.png")})

    # Document
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.polygon([(26, 12), (84, 12), (102, 30), (102, 116), (26, 116)], fill=(255, 252, 245, 255), outline=(51, 65, 85, 255))
    d.polygon([(84, 12), (102, 30), (84, 30)], fill=(203, 213, 225, 255), outline=(51, 65, 85, 255))
    for y in [44, 58, 72, 86]:
        d.line((36, y, 92, y), fill=(100, 116, 139, 255), width=3)
    manifest.append({"name": "document_icon", "category": "icon", **save_png(img, ICONS / "document.png")})

    # Laptop
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rounded_rectangle((18, 20, 110, 84), radius=8, fill=(55, 65, 81, 255), outline=(17, 24, 39, 255), width=3)
    d.rectangle((24, 26, 104, 78), fill=(96, 165, 250, 255))
    d.rounded_rectangle((8, 84, 120, 100), radius=4, fill=(148, 163, 184, 255), outline=(17, 24, 39, 255), width=3)
    manifest.append({"name": "laptop_icon", "category": "icon", **save_png(img, ICONS / "laptop.png")})

    # Chart icon
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rounded_rectangle((12, 12, 116, 116), radius=12, fill=(255, 251, 235, 255), outline=(71, 85, 105, 255), width=3)
    vals = [40, 75, 55, 90]
    colors = [(59,130,246,255),(16,185,129,255),(245,158,11,255),(239,68,68,255)]
    for i, v in enumerate(vals):
        x0 = 28 + i*22
        y0 = 100 - v
        d.rectangle((x0, y0, x0+14, 100), fill=colors[i])
    manifest.append({"name": "chart_icon", "category": "icon", **save_png(img, ICONS / "chart.png")})

    # SVG gear icon
    gear_svg = '''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
  <g fill="#475569" stroke="#1e293b" stroke-width="3">
    <circle cx="64" cy="64" r="22"/>
    <rect x="58" y="6" width="12" height="20" rx="3"/>
    <rect x="58" y="102" width="12" height="20" rx="3"/>
    <rect x="6" y="58" width="20" height="12" rx="3"/>
    <rect x="102" y="58" width="20" height="12" rx="3"/>
    <circle cx="64" cy="64" r="10" fill="#e2e8f0"/>
  </g>
</svg>
'''
    manifest.append({"name": "gear_icon", "category": "icon", **save_svg(gear_svg, ICONS / "gear.svg", (128,128))})


def gen_markers(manifest: list[dict]) -> None:
    # Map pin
    size = 128
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.ellipse((34, 12, 94, 72), fill=(220, 38, 38, 255), outline=(127, 29, 29, 255), width=4)
    d.polygon([(40, 58), (88, 58), (64, 116)], fill=(220, 38, 38, 255), outline=(127, 29, 29, 255))
    d.ellipse((52, 30, 76, 54), fill=(255, 255, 255, 245))
    manifest.append({"name": "map_pin_red", "category": "marker", **save_png(img, MARKERS / "map_pin_red.png")})

    # Arrow marker
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.polygon([(64, 10), (112, 58), (86, 58), (86, 118), (42, 118), (42, 58), (16, 58)], fill=(37, 99, 235, 255), outline=(30, 64, 175, 255))
    manifest.append({"name": "arrow_up_blue", "category": "marker", **save_png(img, MARKERS / "arrow_up_blue.png")})

    # Circle marker
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.ellipse((16, 16, 112, 112), fill=(16, 185, 129, 220), outline=(6, 95, 70, 255), width=6)
    d.ellipse((40, 40, 88, 88), fill=(255, 255, 255, 235))
    manifest.append({"name": "circle_green", "category": "marker", **save_png(img, MARKERS / "circle_green.png")})

    # SVG location marker
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" width="96" height="128" viewBox="0 0 96 128">
  <path d="M48 4C27 4 10 21 10 42c0 29 38 82 38 82s38-53 38-82C86 21 69 4 48 4z" fill="#f59e0b" stroke="#92400e" stroke-width="4"/>
  <circle cx="48" cy="42" r="16" fill="#fffdf5"/>
</svg>
'''
    manifest.append({"name": "map_pin_amber", "category": "marker", **save_svg(svg, MARKERS / "map_pin_amber.svg", (96,128))})


def main() -> None:
    ensure_dirs()
    manifest = []
    gen_textures(manifest)
    gen_icons(manifest)
    gen_markers(manifest)
    (ROOT / "manifest.json").write_text(json.dumps({"assets": manifest}, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(manifest)} assets in {ROOT}")


if __name__ == "__main__":
    main()
