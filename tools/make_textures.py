# -*- coding: utf-8 -*-
"""生成本站要用的纸张/油墨素材（一次性，可重跑）。

    python tools/make_textures.py

输出到 static/：
  paper.jpg          老新闻纸：纤维、纸屑、霉斑、折痕、暗角
  halftone.png       网点 tile（叠在照片上做印刷感）
  stamp-touban.png   朱红「头版」图章（带缺墨）
  seal.png           朱红方印「驿路看世界」（页脚/报头用）
"""
from __future__ import annotations

import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static"
S = 1600
rng = np.random.default_rng(20261130)


def smooth_noise(size: int, cell: int) -> np.ndarray:
    """低频噪声：小网格随机 → 放大 → 模糊，返回 0..1。"""
    h = max(2, size // cell)
    small = rng.normal(0.5, 0.16, (h, h)).clip(0, 1)
    im = Image.fromarray((small * 255).astype("uint8")).resize((size, size), Image.BICUBIC)
    im = im.filter(ImageFilter.GaussianBlur(cell / 2.2))
    return np.asarray(im, dtype=np.float32) / 255.0


def make_paper() -> None:
    base = np.array([233, 224, 203], dtype=np.float32)

    low = smooth_noise(S, 96) - 0.5      # 大块泛黄/发灰
    mid = smooth_noise(S, 22) - 0.5      # 纸浆不匀
    fine = smooth_noise(S, 3) - 0.5      # 细颗粒

    shade = low * 0.05 + mid * 0.028 + fine * 0.022
    img = base[None, None, :] * (1.0 + shade[:, :, None])

    # 偏暖：暗处更黄，亮处偏冷一点
    warm = np.clip(-shade, 0, 1)[:, :, None] * np.array([10, 3, -6], dtype=np.float32)
    img = img + warm

    # 纸张边缘轻微压暗
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    edge = np.minimum.reduce([xx, yy, S - 1 - xx, S - 1 - yy]) / (S * 0.5)
    img *= (0.965 + 0.035 * np.clip(edge * 6, 0, 1))[:, :, None]

    paper = Image.fromarray(np.clip(img, 0, 255).astype("uint8"), "RGB")

    # 纤维：细短线，深浅都有
    fibers = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(fibers)
    for _ in range(5200):
        x, y = rng.integers(0, S, 2)
        ln = int(rng.integers(3, 16))
        ang = rng.normal(0, 0.18) + (0 if rng.random() < 0.75 else np.pi / 2)
        x2, y2 = x + np.cos(ang) * ln, y + np.sin(ang) * ln
        dark = rng.random() < 0.55
        c = (96, 84, 62, int(rng.integers(8, 26))) if dark else (255, 252, 240, int(rng.integers(10, 30)))
        d.line([(x, y), (x2, y2)], fill=c, width=1)
    fibers = fibers.filter(ImageFilter.GaussianBlur(0.35))
    paper = Image.alpha_composite(paper.convert("RGBA"), fibers)

    # 纸屑 / 墨点
    specks = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(specks)
    for _ in range(2600):
        x, y = rng.integers(0, S, 2)
        r = float(rng.uniform(0.4, 1.5))
        a = int(rng.integers(8, 34))
        c = (rng.integers(70, 130), rng.integers(60, 110), rng.integers(40, 80), a)
        d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(v) for v in c))
    paper = Image.alpha_composite(paper, specks.filter(ImageFilter.GaussianBlur(0.3)))

    # 霉斑 / 水渍：边缘几处，低透明度大模糊
    stains = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(stains)
    for _ in range(8):
        cx = int(rng.choice([rng.integers(0, S // 4), rng.integers(S * 3 // 4, S)]))
        cy = int(rng.choice([rng.integers(0, S // 5), rng.integers(S * 4 // 5, S)]))
        rx, ry = int(rng.integers(40, 220)), int(rng.integers(30, 190))
        a = int(rng.integers(4, 10))
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(146, 112, 62, a))
    stains = stains.filter(ImageFilter.GaussianBlur(26))
    paper = Image.alpha_composite(paper, stains)

    # 两圈咖啡渍
    rings = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(rings)
    for cx, cy, r, a in [(S * 0.16, S * 0.24, 120, 13), (S * 0.86, S * 0.68, 86, 9)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(132, 96, 52, a), width=int(rng.integers(2, 5)))
    rings = rings.filter(ImageFilter.GaussianBlur(2.4))
    paper = Image.alpha_composite(paper, rings)

    # 不画贯穿整页的折痕，避免在网页上形成一条压字的竖线

    paper.convert("RGB").save(OUT / "paper.jpg", quality=86, subsampling=1, optimize=True)
    print("paper.jpg", (OUT / "paper.jpg").stat().st_size // 1024, "KB")


def make_halftone() -> None:
    t = 6
    im = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2.5, 2.5, 3.5, 3.5], fill=(20, 17, 12, 165))
    im.save(OUT / "halftone.png")
    print("halftone.png")


def _rough(im: Image.Image, keep: float = 0.9, seed: int = 1) -> Image.Image:
    """给图章做缺墨：随机擦掉一部分像素，边缘再磨一点。"""
    r = random.Random(seed)
    a = np.asarray(im.getchannel("A"), dtype=np.float32).copy()
    h, w = a.shape
    noise = rng.random((h, w))
    a *= (noise < keep).astype(np.float32)
    # 边缘侵蚀
    er = Image.fromarray((a > 60).astype("uint8") * 255).filter(ImageFilter.MinFilter(3))
    a = np.minimum(a, np.asarray(er, dtype=np.float32))
    out = im.copy()
    out.putalpha(Image.fromarray(np.clip(a, 0, 255).astype("uint8")))
    return out


def make_stamps() -> None:
    red = (150, 36, 28)

    # 头版：双线框 + 字
    w, h = 168, 76
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([2, 2, w - 3, h - 3], outline=red, width=5)
    d.rectangle([8, 8, w - 9, h - 9], outline=red, width=2)
    f = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 34)
    txt = "头版"
    bb = d.textbbox((0, 0), txt, font=f)
    d.text(((w - (bb[2] - bb[0])) / 2 - bb[0], (h - (bb[3] - bb[1])) / 2 - bb[1] - 2), txt, font=f, fill=red)
    im = _rough(im, 0.97, 7).rotate(-3.2, expand=True, resample=Image.BICUBIC)
    im.save(OUT / "stamp-touban.png")

    # 方印：单字「驿」
    s = 132
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([3, 3, s - 4, s - 4], outline=red, width=7)
    f = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 80)
    bb = d.textbbox((0, 0), "驿", font=f)
    d.text(((s - (bb[2] - bb[0])) / 2 - bb[0], (s - (bb[3] - bb[1])) / 2 - bb[1]), "驿", font=f, fill=red)
    im = _rough(im, 0.9, 11).rotate(2.4, expand=True, resample=Image.BICUBIC)
    im.save(OUT / "seal.png")
    print("stamps")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    make_paper()
    make_halftone()
    make_stamps()
