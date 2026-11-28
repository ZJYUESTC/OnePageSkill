#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract_slides.py — 批量抽取课件 PDF 的每页文字（可选渲染成图片）。

用法：
    python extract_slides.py --input "course/*.pdf" --out work/slides.jsonl
    python extract_slides.py --input "course/*.pdf" --out work/slides.jsonl \
        --images-dir work/pages --dpi 110 --pages "1-3,7,10-12"

输出 JSONL，每行：
    {"file": "...", "page": 3, "width_pt": 960.0, "height_pt": 720.0, "text": "..."}

说明：
    - 公式常被抽成碎片，文字只用于“定位知识点在第几页”，排版时必须回原页核对；
    - --pages 只影响图片渲染，文字始终全文抽取；
    - 图片命名：<pdf 名>__p<页码>.jpg。
"""

import argparse
import glob
import json
import re
from pathlib import Path

import pymupdf


def parse_pages(spec, total):
    if not spec:
        return set(range(1, total + 1))
    out = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return {p for p in out if 1 <= p <= total}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="glob，如 'course/*.pdf'")
    ap.add_argument("--out", required=True)
    ap.add_argument("--images-dir", default=None)
    ap.add_argument("--dpi", type=int, default=110)
    ap.add_argument("--pages", default=None)
    ap.add_argument("--jpg-quality", type=int, default=80)
    args = ap.parse_args()

    files = sorted(glob.glob(args.input))
    if not files:
        raise SystemExit("没有匹配到文件：" + args.input)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if args.images_dir:
        Path(args.images_dir).mkdir(parents=True, exist_ok=True)

    total_pages = 0
    with out_path.open("w", encoding="utf-8") as fh:
        for fp in files:
            doc = pymupdf.open(fp)
            pages = parse_pages(args.pages, doc.page_count)
            stem = re.sub(r"[^\w\-]+", "_", Path(fp).stem)
            for i, page in enumerate(doc, 1):
                text = page.get_text("text")
                rec = {
                    "file": fp,
                    "page": i,
                    "width_pt": round(page.rect.width, 1),
                    "height_pt": round(page.rect.height, 1),
                    "text": text,
                }
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                total_pages += 1
                if args.images_dir and i in pages:
                    pix = page.get_pixmap(dpi=args.dpi)
                    img = Path(args.images_dir) / ("%s__p%03d.jpg" % (stem, i))
                    pix.save(str(img), jpg_quality=args.jpg_quality)
            total = doc.page_count
            doc.close()
            print("[ok] %s -> %d pages" % (fp, total))
    print("[done] %d files, %d page records -> %s" % (len(files), total_pages, out_path))


if __name__ == "__main__":
    main()
