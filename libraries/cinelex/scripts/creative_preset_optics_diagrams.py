"""Author focal-length and aperture diagram covers locally with Pillow.

Run from the repository root with --output ASSET_DIRECTORY --manifest MANIFEST.
The generated covers can be installed with install_creative_preset_covers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, SCALE = 640, 360, 3
BACKGROUND = "#000000"
STROKE = "#587a94"
FILL = "#111a21"
REFERENCES = [
    "https://www.fujifilm.com/us/en/business/optical-devices/mvlens/terms",
    "https://asset.fujifilm.com/www/in/files/2022-02/23f1b2d4d9dcfcbc488f213ee292dd07/fujinon_cctv_lens_catalog_en.pdf",
]
FONT_PATH = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"


def text(draw, position, value, size, fill="#eeeeee"):
    font = ImageFont.truetype(FONT_PATH, round(size * SCALE))
    draw.text(tuple(round(v * SCALE) for v in position), value, font=font, fill=fill, anchor="mm")


def focal_diagram(draw, focal):
    angle = 2 * math.atan(36 / (2 * focal))
    center_x, center_y, radius = 320, 238, 202
    arc = [
        (center_x + radius * math.sin(t), center_y - radius * math.cos(t))
        for t in [-angle / 2 + angle * i / 100 for i in range(101)]
    ]
    points = [(center_x, center_y), *arc, (center_x, center_y)]
    scaled = [(round(x * SCALE), round(y * SCALE)) for x, y in points]
    draw.polygon(scaled, fill=FILL)
    draw.line(scaled, fill=STROKE, width=2 * SCALE, joint="curve")
    draw.rounded_rectangle((294 * SCALE, 244 * SCALE, 346 * SCALE, 281 * SCALE), radius=9 * SCALE, fill="#8c8c8c")
    draw.rounded_rectangle((306 * SCALE, 232 * SCALE, 334 * SCALE, 247 * SCALE), radius=3 * SCALE, fill="#b4b4b4")
    text(draw, (320, 310), f"{focal}mm", 30)
    text(draw, (320, 342), f"全画幅 · 水平视角 {math.degrees(angle):.1f}°", 16, "#999999")
    return {"projection": "rectilinear", "sensorWidthMm": 36, "focalLengthMm": focal,
            "horizontalFovDegrees": round(math.degrees(angle), 6), "diagramRadiusPx": radius}


def aperture_diagram(draw, number, label, depth):
    center_x, center_y, outer_radius = 320, 142, 106
    # At a fixed focal length the entrance-pupil diameter is proportional to 1/N.
    inner_radius = 91 * 0.95 / number
    bounds = tuple(round(v * SCALE) for v in (center_x - outer_radius, center_y - outer_radius,
                                              center_x + outer_radius, center_y + outer_radius))
    draw.ellipse(bounds, fill="#535a60", outline="#2e3337", width=4 * SCALE)
    for blade in range(10):
        angle = math.tau * blade / 10
        start = (center_x + inner_radius * math.cos(angle), center_y + inner_radius * math.sin(angle))
        end = (center_x + (outer_radius - 4) * math.cos(angle + .38),
               center_y + (outer_radius - 4) * math.sin(angle + .38))
        draw.line([tuple(round(v * SCALE) for v in point) for point in (start, end)],
                  fill="#282e33", width=SCALE)
    opening = tuple(round(v * SCALE) for v in (center_x - inner_radius, center_y - inner_radius,
                                               center_x + inner_radius, center_y + inner_radius))
    draw.ellipse(opening, fill="#080d10", outline="#b3b9bb", width=SCALE)
    text(draw, (320, 288), label, 30)
    text(draw, (320, 326), depth, 20, "#aaaaaa")
    return {"fixedFocalLength": True, "relativeEntrancePupilDiameter": round(0.95 / number, 8),
            "fNumber": number, "openingRadiusPx": inner_radius, "maximumOpeningRadiusPx": 91,
            "bladeIllustration": "10-blade schematic", "depthLabel": depth}


def build(output: Path, manifest_path: Path):
    seed = Path(__file__).resolve().parents[1] / "data/camera-atomic-presets-v1.json"
    presets = json.loads(seed.read_text(encoding="utf-8"))["presets"]
    entries = []
    images = {"focal_length": [], "aperture": []}
    for preset in presets:
        category = preset["categoryId"]
        if category not in images:
            continue
        image = Image.new("RGB", (WIDTH * SCALE, HEIGHT * SCALE), BACKGROUND)
        draw = ImageDraw.Draw(image)
        if category == "focal_length":
            geometry = focal_diagram(draw, int(preset["englishName"].split("mm")[0]))
        else:
            label, depth = preset["name"].split(" ", 1)
            geometry = aperture_diagram(draw, float(label[2:]), label, depth)
        image = image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        relative = f"previews/{category}/{preset['id']}.webp"
        destination = output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        image.save(destination, "WEBP", lossless=True)
        images[category].append(image)
        entries.append({
            "id": preset["id"], "image": relative, "width": WIDTH, "height": HEIGHT, "simulated": True,
            "source": {
                "page": REFERENCES[0], "references": REFERENCES, "creator": "AIGC-Workbench",
                "license": "original", "redistributionAllowed": True,
                "assetOrigin": "original-educational-diagram", "previewKind": "diagram",
                "reviewStatus": "geometry-and-image-checked", "reviewedAt": "2026-11-16",
                "styleReference": "用户提供的焦距视野扇形与光圈叶片参考图，重新绘制几何图形。",
                "geometry": geometry, "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
                "modifications": "本地几何绘制，3 倍分辨率抗锯齿后输出 640×360 无损 WebP。",
                "notes": "景深标签沿用预设，示意图比较固定焦距下的相对入瞳开孔。" if category == "aperture"
                         else "全画幅 36mm 水平尺寸，直线投影视角公式 2 atan(36/(2f))。",
            },
        })
    for category, covers in images.items():
        sheet = Image.new("RGB", (WIDTH * 3, HEIGHT * math.ceil(len(covers) / 3)), BACKGROUND)
        for index, cover in enumerate(covers):
            sheet.paste(cover, ((index % 3) * WIDTH, (index // 3) * HEIGHT))
        sheet.resize((960, sheet.height // 2), Image.Resampling.LANCZOS).save(output / f"{category}-contact-sheet.webp", lossless=True)
    manifest = {"schemaVersion": "1.0.0", "packId": "workbench.optics-diagram-covers-v1",
                "name": "焦距与光圈演示图封面 V1", "date": "2026-11-16", "coverCount": len(entries), "entries": entries}
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"covers": len(entries), "focalLength": len(images["focal_length"]), "aperture": len(images["aperture"])}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    build(args.output, args.manifest)
