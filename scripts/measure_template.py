#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
measure_template.py — 测量一份模板纸（PDF 或扫描图）第 1 页的可用区。

用法：
    python measure_template.py --template 模板.pdf --out template.json
    python measure_template.py --template 模板.jpg --out template.json --margin-mm 3

输出 JSON：
    page_mm                页面尺寸
    header_ink_end_mm      表头（含注意事项）最后一行墨迹的位置
    suggested_start_mm     建议正文起始位置（= header_ink_end + margin）
    seal_bbox_mm           红色印章外框（检测不到为 null）
    content_bottom_mm      版心底边（页高 − 下边距）
"""

import argparse
import json
from pathlib import Path

import pymupdf
from PIL import Image


def load_page(path, page=1, dpi=150):
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        doc = pymupdf.open(str(p))
        pg = doc[page - 1]
        pix = pg.get_pixmap(dpi=dpi)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        doc.close()
        return img
    return Image.open(str(p)).convert("RGB")


def row_has_ink(img, y, x_margin_px, threshold=200):
    g = img.convert("L")
    w, _ = g.size
    px = g.load()
    for x in range(x_margin_px, w - x_margin_px, 2):
        if px[x, y] < threshold:
            return True
    return False


def detect_seal(img):
    """红色印章：R 明显大于 G/B。返回像素 bbox 或 None。"""
    rgb = img.convert("RGB")
    w, h = rgb.size
    px = rgb.load()
    xs, ys = [], []
    step = 3
    for y in range(0, h, step):
        for x in range(0, w, step):
            r, g, b = px[x, y][:3]
            if r > 130 and r - g > 50 and r - b > 50:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True)
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--out", default="template.json")
    ap.add_argument("--margin-mm", type=float, default=3.0)
    ap.add_argument("--header-frac", type=float, default=0.62,
                    help="在页面高度的前百分之几里找表头末行")
    ap.add_argument("--dpi", type=int, default=150)
    args = ap.parse_args()

    img = load_page(args.template, args.page, args.dpi)
    W, H = img.size
    mm_per_px_y = 297.0 / H
    mm_per_px_x = 210.0 / W
    margin_px = int(2.0 / mm_per_px_x)

    limit = int(H * args.header_frac)
    last_ink = 0
    for y in range(limit):
        if row_has_ink(img, y, margin_px):
            last_ink = y
    header_end_mm = last_ink * mm_per_px_y
    suggested = header_end_mm + args.margin_mm

    seal = detect_seal(img)
    seal_mm = None
    if seal:
        x0, y0, x1, y1 = seal
        seal_mm = [round(x0 * mm_per_px_x, 1), round(y0 * mm_per_px_y, 1),
                   round(x1 * mm_per_px_x, 1), round(y1 * mm_per_px_y, 1)]

    result = {
        "name": Path(args.template).stem,
        "page_mm": [round(210.0, 1), round(297.0, 1)],
        "header_ink_end_mm": round(header_end_mm, 1),
        "suggested_content_start_mm": round(suggested, 1),
        "seal_bbox_mm": seal_mm,
        "content_bottom_mm": 291.0,
        "margins_mm": {"top": 8, "right": 6.5, "bottom": 6, "left": 6.5},
        "pad_mm": round(suggested - 8.0, 1),
        "notes": [
            "pad = suggested_content_start_mm - margins_mm.top",
            "若模板有页脚，margins_mm.bottom 需要相应加大",
        ],
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
