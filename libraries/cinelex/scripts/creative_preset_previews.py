"""Build the small review batch with a local software camera and original scene.

This is an offline authoring tool. It is never imported by the application.
Run with --output /path/to/review. Photos are downloaded separately after
checking their source pages, then supplied through --photos.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

WIDTH, HEIGHT = 960, 540
SAMPLES = ["film.portra-400", "film.double-x", "lens.spherical", "lens.anamorphic",
           "focal_length.24mm", "focal_length.85mm", "aperture.f14", "aperture.f11",
           "angle.eye-level", "angle.low-angle", "motion.dolly-in", "motion.pan-right"]


def box(center, scale, color):
    vertices = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], dtype=float)
    vertices = vertices * np.array(scale) / 2 + np.array(center)
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return [(vertices[list(indices)], color) for indices in faces]


def ellipsoid(center, scale, color):
    faces = []
    def point(latitude, longitude):
        return np.array([math.cos(latitude) * math.cos(longitude), math.sin(latitude), math.cos(latitude) * math.sin(longitude)]) * np.array(scale) + center
    for i in range(8):
        a, b = -math.pi / 2 + i * math.pi / 8, -math.pi / 2 + (i + 1) * math.pi / 8
        for j in range(16):
            c, d = j * math.tau / 16, (j + 1) * math.tau / 16
            faces.append((np.array([point(a, c), point(b, c), point(b, d), point(a, d)]), color))
    return faces


def scene():
    objects = []
    for x in range(-9, 10):
        for z in range(-5, 23):
            tone = 75 + ((x + z) % 2) * 6
            objects.append(box((x, -.04, z), (.98, .05, .98), (tone, tone + 7, tone + 10)))
    for x, z, height in [(-5, 5, 5), (5, 8, 6), (-5, 15, 7), (6, 18, 8), (-8, 21, 10)]:
        objects.append(box((x, height / 2, z), (3, height, 3), (84, 105, 117)))
        objects.append(box((x + .1, height / 2, z - 1.51), (1.8, height - .9, .02), (43, 64, 77)))
        for y in np.arange(.8, height, 1.1):
            objects.append(box((x, y, z - 1.54), (2, .07, .04), (151, 165, 167)))
    for z in range(3, 18, 3):
        for x in (-2.7, 3.5):
            objects.append(box((x, 1.5, z), (.15, 3, .15), (165, 171, 166)))
            objects.append(ellipsoid(np.array([x, 2.85, z]), (.13, .13, .13), (255, 218, 158)))
    # Near rails and a blue distant sculpture make parallax and depth visible.
    objects.append(box((-1.5, .7, -1.5), (2.2, .12, .12), (189, 92, 53)))
    for x in (-2.5, -1.5, -.5):
        objects.append(box((x, .35, -1.5), (.09, .7, .09), (173, 76, 43)))
    objects.append(ellipsoid(np.array([1.3, .65, 8]), (.45, .65, .45), (62, 145, 172)))
    gold = (217, 158, 57)
    for center, scale in [((0, 1.65, 1), (.16, .22, .17)), ((0, 1.2, 1), (.27, .34, .15)),
                          ((0, .83, 1), (.21, .16, .14)), ((-.12, .43, 1), (.09, .38, .09)),
                          ((.12, .43, 1), (.09, .38, .09)), ((-.34, 1.1, 1), (.08, .32, .09)),
                          ((.34, 1.1, 1), (.08, .32, .09))]:
        objects.append(ellipsoid(np.array(center), scale, gold))
    # Facial direction is readable without changing the shared mannequin.
    objects.append(ellipsoid(np.array([0, 1.65, .82]), (.035, .04, .055), (236, 177, 77)))
    return objects


SCENE = scene()


def render(*, position=(0, 1.55, -7), target=(0, 1.0, 1), focal=50, aperture=8, focus=8, oval=False):
    camera = np.array(position, dtype=float)
    forward = np.array(target, dtype=float) - camera
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, np.array([0., 1., 0.]))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    projection = WIDTH * focal / 36
    backdrop = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    for y in range(HEIGHT):
        backdrop[y, :, :] = np.array([41, 61, 78]) + int(16 * y / HEIGHT)
    output = Image.fromarray(backdrop).convert("RGBA")
    layers = []
    for faces in SCENE:
        projected = []
        for vertices, color in faces:
            delta = vertices - camera
            depth = delta @ forward
            if min(depth) <= .1:
                continue
            screen = np.stack([WIDTH / 2 + delta @ right / depth * projection, HEIGHT / 2 - delta @ up / depth * projection], axis=1)
            if screen[:, 0].max() < -100 or screen[:, 0].min() > WIDTH + 100 or screen[:, 1].max() < -100 or screen[:, 1].min() > HEIGHT + 100:
                continue
            normal = np.cross(vertices[1] - vertices[0], vertices[2] - vertices[0])
            length = np.linalg.norm(normal)
            shade = .62 + .38 * abs(normal @ np.array([-.4, .8, -.45]) / length) if length > 1e-8 else 1
            projected.append((float(depth.mean()), [tuple(point) for point in screen], tuple(int(min(255, channel * shade)) for channel in color)))
        if projected:
            layers.append((sum(face[0] for face in projected) / len(projected), projected))
    for distance, faces in sorted(layers, reverse=True, key=lambda item: item[0]):
        layer = Image.new("RGBA", (WIDTH, HEIGHT))
        draw = ImageDraw.Draw(layer)
        for _, points, color in sorted(faces, reverse=True, key=lambda item: item[0]):
            draw.polygon(points, fill=(*color, 255))
        # Thin-lens circle of confusion in sensor millimetres, mapped to pixels.
        coc = focal * focal * abs(distance - focus) / (aperture * distance * (focus * 1000 - focal))
        radius = min(18, coc / 36 * WIDTH / 2)
        if radius > .4:
            if oval:
                layer = layer.resize((WIDTH, HEIGHT // 2)).filter(ImageFilter.GaussianBlur(radius)).resize((WIDTH, HEIGHT))
            else:
                layer = layer.filter(ImageFilter.GaussianBlur(radius))
        output = Image.alpha_composite(output, layer)
    return output.convert("RGB")


def sample(identifier, time=0):
    settings = {}
    if identifier.startswith("focal_length."):
        settings["focal"] = int(identifier.split('.')[1].replace('mm', ''))
    if identifier.startswith("aperture."):
        settings.update(position=(0, 1.55, -3), target=(0, 1.3, 1), focal=50, focus=4, aperture=1.4 if identifier.endswith("f14") else 11)
    if identifier == "angle.low-angle":
        settings.update(position=(0, .35, -7), target=(0, 1.2, 1))
    if identifier.startswith("lens."):
        settings.update(position=(0, 1.55, -3), target=(0, 1.3, 1), focal=50, focus=4, aperture=1.4, oval=identifier.endswith("anamorphic"))
    if identifier == "motion.dolly-in":
        settings.update(position=(0, 1.55, -8 + 3 * time), target=(0, 1.0, 1), focal=35)
    if identifier == "motion.pan-right":
        angle = -.18 + .36 * time
        settings.update(position=(0, 1.55, -7), target=(-math.sin(angle) * 8, 1.0, -7 + math.cos(angle) * 8), focal=35)
    image = render(**settings)
    if identifier.startswith("film."):
        values = np.asarray(image, dtype=float) / 255
        random = np.random.default_rng(42)
        if identifier.endswith("double-x"):
            grey = values @ np.array([.299, .587, .114])
            values = np.repeat(grey[:, :, None], 3, axis=2)
            values = (values - .45) * 1.15 + .45
        else:
            values = values * np.array([1.06, 1.01, .95]) * .9 + .055
        values += random.normal(0, .009 if identifier.endswith("double-x") else .004, values.shape[:2])[:, :, None]
        image = Image.fromarray(np.uint8(np.clip(values, 0, 1) * 255))
    return image.resize((640, 360), Image.Resampling.LANCZOS)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--photos", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    entries = []
    for identifier in SAMPLES:
        category = identifier.split('.')[0]
        path = Path("previews") / category / f"{identifier}.webp"
        (args.output / path).parent.mkdir(parents=True, exist_ok=True)
        sample(identifier, .5).save(args.output / path, "WEBP", quality=85)
        video_path = None
        if category == "motion":
            video_path = path.with_suffix(".mp4")
            command = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "640x360", "-r", "20", "-i", "-", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "25", "-movflags", "+faststart", str(args.output / video_path)]
            process = subprocess.Popen(command, stdin=subprocess.PIPE)
            try:
                for frame in range(80):
                    process.stdin.write(sample(identifier, frame / 79).tobytes())
            finally:
                process.stdin.close()
            if process.wait() != 0:
                raise RuntimeError("视频编码失败")
        entries.append({"id": identifier, "image": str(path), "video": str(video_path) if video_path else None, "simulated": True,
                        "source": {"creator": "AIGC-Workbench", "license": "original", "assetOrigin": "local-software-render", "modifications": "统一原创场景，针孔投影与分层景深示意；胶片为色彩颗粒示意", "reviewStatus": "awaiting-user-review"}})
    if args.photos:
        photos = json.loads((args.photos / "sources.json").read_text())
        for record in photos:
            image = ImageOps.exif_transpose(Image.open(args.photos / record["filename"]).convert("RGB"))
            image.thumbnail((620, 340), Image.Resampling.LANCZOS)
            background = Image.new("RGB", (640, 360), (35, 39, 43))
            background.paste(image, ((640 - image.width) // 2, (360 - image.height) // 2))
            path = Path("previews/camera") / f"{record['id']}.webp"
            (args.output / path).parent.mkdir(parents=True, exist_ok=True)
            background.save(args.output / path, "WEBP", quality=85)
            entries.append({"id": record["id"], "image": str(path), "video": None, "simulated": False, "source": record["source"]})
    for entry in entries:
        entry["source"]["sha256"] = hashlib.sha256((args.output / entry["image"]).read_bytes()).hexdigest()
        if entry["video"]:
            entry["source"]["videoSha256"] = hashlib.sha256((args.output / entry["video"]).read_bytes()).hexdigest()
    (args.output / "samples.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n")
    print(f"Created {len(entries)} review covers and 2 motion clips at {args.output}")


if __name__ == "__main__":
    main()
