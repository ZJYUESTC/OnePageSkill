#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
overlay_check.py — 把成品第 1 页叠印到模板扫描件上，检查是否压到表头/印章。

用法：
    python overlay_check.py --pdf out.pdf --template 模板.jpg --page 1 \
        --safe-y-mm 89 --out out/overlay.png

可选：
    --seal-zone x1,y1,x2,y2     印章矩形（mm），在该区域内的墨点也会被统计
    --dpi 150                   模板为 PDF 时的渲染精度

输出：
    - overlay.png（红色安全线 + 印章框）
    - 控制台 JSON：safe_zone_ink / seal_zone_ink / topmost_ink_mm / verdict
"""

import argparse
import json
from pathlib import Path

import pymupdf
from PIL import Image, ImageChops, ImageDraw

MM = 72.0 / 25.4  # 1mm = 2.8346pt


def load_template(path, page=1, dpi=150):
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        doc = pymupdf.open(str(p))
        pg = doc[page - 1]
        pix = pg.get_pixmap(dpi=dpi)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        doc.close()
        return img
    return Image.open(str(p)).convert("RGB")


def render_page(pdf_path, page, target_w):
    doc = pymupdf.open(str(pdf_path))
    pg = doc[page - 1]
    zoom = target_w / pg.rect.width
    pix = pg.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    doc.close()
    return img


def ink_count(img, box):
    """box=(x0,y0,x1,y1) 像素；统计该区域内非白像素数。"""
    crop = img.crop(box).convert("L")
    hist = crop.histogram()
    dark = sum(hist[:200])
    return dark


def topmost_ink_mm(img, threshold=200):
    g = img.convert("L")
    w, h = g.size
    px = g.load()
    for y in range(h):
        for x in range(0, w, 2):
            if px[x, y] < threshold:
                return y / h * 297.0
    return None


def ink_bands(img, y0, y1, threshold=200, max_bands=6):
    """返回 [y0,y1] 行区间内的连续墨带：[(start_mm, end_mm, x_max_mm), ...]"""
    g = img.convert("L")
    w, h = g.size
    px = g.load()
    mm_x = 210.0 / w
    mm_y = 297.0 / h
    bands = []
    start = None
    xmax = 0
    for y in range(y0, y1):
        row_ink = False
        row_xmax = 0
        for x in range(0, w, 2):
            if px[x, y] < threshold:
                row_ink = True
                row_xmax = x
        if row_ink:
            if start is None:
                start = y
                xmax = row_xmax
            else:
                xmax = max(xmax, row_xmax)
        else:
            if start is not None:
                bands.append((round(start * mm_y, 1), round(y * mm_y, 1), round(xmax * mm_x, 1)))
                start = None
                xmax = 0
    if start is not None:
        bands.append((round(start * mm_y, 1), round(y1 * mm_y, 1), round(xmax * mm_x, 1)))
    return bands[:max_bands]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--template", required=True)
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--safe-y-mm", type=float, required=True)
    ap.add_argument("--seal-zone", default=None, help="x1,y1,x2,y2 单位 mm")
    ap.add_argument("--allow-band", action="append", default=[],
                    help="允许落墨的矩形（mm）：x1,y1,x2,y2，可重复。"
                         "顶部速查块放在模板标题上方时用它放行。")
    ap.add_argument("--out", default="overlay.png")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--threshold", type=int, default=200)
    args = ap.parse_args()

    tpl = load_template(args.template, page=1, dpi=args.dpi)
    W, H = tpl.size
    ours = render_page(args.pdf, args.page, W)
    if ours.size != tpl.size:
        ours = ours.resize(tpl.size, Image.LANCZOS)

    comp = ImageChops.multiply(tpl, ours)
    safe_px = int(args.safe_y_mm / 297.0 * H)
    # 整体安全线以上统计，再扣掉允许带（如顶部速查块）里的墨
    ink_safe = ink_count(ours, (0, 0, W, safe_px))
    allowed = []
    for band in args.allow_band:
        x1, y1, x2, y2 = [float(v) for v in band.split(",")]
        box = (int(x1 / 210 * W), int(y1 / 297 * H),
               int(x2 / 210 * W), int(y2 / 297 * H))
        allowed.append((box, ink_count(ours, box)))
    for box, cnt in allowed:
        ink_safe = max(0, ink_safe - cnt)
    top = topmost_ink_mm(ours, args.threshold)
    bands = ink_bands(ours, 0, safe_px, args.threshold)

    seal_ink = None
    seal_px = None
    if args.seal_zone:
        x1, y1, x2, y2 = [float(v) for v in args.seal_zone.split(",")]
        seal_px = (int(x1 / 210 * W), int(y1 / 297 * H), int(x2 / 210 * W), int(y2 / 297 * H))
        seal_ink = ink_count(ours, seal_px)

    draw = ImageDraw.Draw(comp)
    draw.line([(0, safe_px), (W, safe_px)], fill=(200, 30, 30), width=3)
    if seal_px:
        draw.rectangle(seal_px, outline=(200, 30, 30), width=3)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    comp.save(args.out)

    verdict = "PASS"
    if ink_safe > 0:
        verdict = "FAIL: 安全线以上有墨，调大 --pad"
    if seal_ink and seal_ink > 0:
        verdict = "FAIL: 压到印章区，给速查块加 max-width 或调 pad"

    print(json.dumps({
        "safe_y_mm": args.safe_y_mm,
        "allowed_bands": args.allow_band,
        "allowed_band_ink": [c for _, c in allowed],
        "safe_zone_ink": ink_safe,
        "seal_zone_ink": seal_ink,
        "topmost_ink_mm": round(top, 2) if top is not None else None,
        "ink_bands_above_safe": bands,
        "verdict": verdict,
        "overlay": str(Path(args.out).resolve()),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
