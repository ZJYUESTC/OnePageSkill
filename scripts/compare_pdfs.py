#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
compare_pdfs.py — 比较两次生成的 PDF 是否“几乎一样”。

为什么不是逐字节比较：
    浏览器/字体/渲染器的微小差异会让 PDF 字节不同，但版面应当一致。
    本脚本比较真正影响阅读的四件事：页数、文字、版面底部位置、墨迹分布。

用法：
    python compare_pdfs.py --a old.pdf --b new.pdf --out diff.json
    python compare_pdfs.py --a a.pdf --b b.pdf --tol-bottom-pt 3 --tol-ink 0.010

判定：
    PASS  页数相同、文字相似度 ≥ 0.995、每页底部差 ≤ 3pt、墨迹差异 ≤ 1%
    WARN  文字 ≥ 0.98 或 底部 ≤ 6pt 或 墨迹 ≤ 2%
    FAIL  其它
"""

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

try:
    import pymupdf
except ImportError:
    import fitz as pymupdf

from PIL import Image, ImageChops


FOOTER_RE = re.compile(r"第\s*\d+\s*页")


def load(path):
    doc = pymupdf.open(str(path))
    texts, bottoms = [], []
    for page in doc:
        texts.append(page.get_text("text"))
        ys = []
        for b in page.get_text("blocks"):
            if FOOTER_RE.search(b[4] or ""):
                continue          # 页码不参与版面比较
            ys.append(b[3])
        for img in page.get_images(full=True):
            for r in page.get_image_rects(img[0]):
                ys.append(r.y1)
        bottoms.append(max(ys) if ys else 0.0)
    n = doc.page_count
    doc.close()
    return n, texts, bottoms


def norm(t):
    return re.sub(r"\s+", "", t)


def ink_ratio(a, b, dpi=100):
    """把两页都栅格化后比较墨迹；返回 (平均差比例, 差异像素比例)。"""
    doc_a, doc_b = pymupdf.open(str(a)), pymupdf.open(str(b))
    total_mean, total_pix = [], []
    for pa, pb in zip(doc_a, doc_b):
        ia = Image.frombytes("L", (pa.get_pixmap(dpi=dpi).width, pa.get_pixmap(dpi=dpi).height),
                             pa.get_pixmap(dpi=dpi).samples)
        ib = Image.frombytes("L", (pb.get_pixmap(dpi=dpi).width, pb.get_pixmap(dpi=dpi).height),
                             pb.get_pixmap(dpi=dpi).samples)
        if ia.size != ib.size:
            ib = ib.resize(ia.size, Image.LANCZOS)
        diff = ImageChops.difference(ia, ib)
        hist = diff.histogram()
        total = sum(hist) or 1
        mean = sum(i * c for i, c in enumerate(hist)) / total / 255.0
        big = sum(hist[32:]) / total
        total_mean.append(mean)
        total_pix.append(big)
    doc_a.close()
    doc_b.close()
    return (sum(total_mean) / len(total_mean) if total_mean else 0.0,
            sum(total_pix) / len(total_pix) if total_pix else 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True, help="基准 PDF")
    ap.add_argument("--b", required=True, help="新生成的 PDF")
    ap.add_argument("--out", default="diff.json")
    ap.add_argument("--tol-bottom-pt", type=float, default=3.0)
    ap.add_argument("--tol-ink", type=float, default=0.010)
    args = ap.parse_args()

    na, ta, ba = load(args.a)
    nb, tb, bb = load(args.b)

    if na != nb:
        result = {
            "verdict": "FAIL",
            "reason": "页数不同：%d vs %d" % (na, nb),
            "pages": [na, nb],
        }
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1

    text_a = norm("".join(ta))
    text_b = norm("".join(tb))
    sim = difflib.SequenceMatcher(None, text_a, text_b).ratio()

    bottom_diff = [round(abs(x - y), 2) for x, y in zip(ba, bb)]
    max_bottom = max(bottom_diff) if bottom_diff else 0.0

    mean_ink, pix_ink = ink_ratio(args.a, args.b)

    verdict = "PASS"
    reason = []
    if sim < 0.995:
        verdict = "WARN" if sim >= 0.98 else "FAIL"
        reason.append("文字相似度 %.4f" % sim)
    if max_bottom > args.tol_bottom_pt:
        verdict = "WARN" if verdict == "PASS" and max_bottom <= 6 else ("FAIL" if max_bottom > 6 else verdict)
        reason.append("页面底部最大差 %.1fpt" % max_bottom)
    if mean_ink > args.tol_ink:
        verdict = "WARN" if verdict == "PASS" and mean_ink <= 0.02 else ("FAIL" if mean_ink > 0.02 else verdict)
        reason.append("墨迹平均差 %.4f" % mean_ink)

    result = {
        "verdict": verdict,
        "reason": reason or ["完全一致（在容差内）"],
        "pages": na,
        "text_similarity": round(sim, 5),
        "page_bottoms_a": [round(x, 1) for x in ba],
        "page_bottoms_b": [round(x, 1) for x in bb],
        "bottom_diff_pt": bottom_diff,
        "ink_mean_diff": round(mean_ink, 5),
        "ink_pixel_diff": round(pix_ink, 5),
        "tolerances": {"bottom_pt": args.tol_bottom_pt, "ink": args.tol_ink},
    }
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
