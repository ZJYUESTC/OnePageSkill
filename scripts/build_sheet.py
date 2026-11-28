#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_sheet.py — HTML → 一页纸 PDF（A4，两页），自动选择栏数并配平字号。

三条规则：
    1) 栏数不写死：按知识总量在 2 / 3 / 4 栏里选（--cols auto 默认）；
    2) 字号只要不低于“A4 印刷可读极限”（默认 6.5pt），能大就大；
    3) 排不满 → 先放大字号/加内容，报 UNDERFILL；超过页数 → 先缩字号，仍超则报 TOO_LONG。

用法：
    python build_sheet.py --html sheet.html --out out.pdf --fit
    python build_sheet.py --html sheet.html --out out.pdf --fit --cols 4
    python build_sheet.py --html sheet.html --out out.pdf --fs 7.4 --pad 81mm --cols 3

退出码：
    0 成功；2 内容不足（UNDERFILL）；3 内容过多（TOO_LONG）。
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import pymupdf
except ImportError:
    import fitz as pymupdf

DEFAULT_BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/microsoft-edge",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


def find_browser(explicit=None):
    if explicit:
        if Path(explicit).exists():
            return explicit
        raise SystemExit("找不到指定的浏览器：%s" % explicit)
    for p in DEFAULT_BROWSERS:
        if Path(p).exists():
            return p
    for name in ("msedge", "google-chrome", "chromium", "chrome"):
        w = shutil.which(name)
        if w:
            return w
    raise SystemExit("未找到 Edge/Chrome，请用 --edge 指定")


def inject_vars(html, fs, pad_mm, cols):
    override = (
        "<style id=\"fit-override\">"
        ":root{--fs:%spt;--pad:%smm;--cols:%d}"
        "body{font-size:%spt}"
        ".pad{height:%smm}"
        ".cols{column-count:%d}"
        "</style>" % (fs, pad_mm, cols, fs, pad_mm, cols)
    )
    if "</head>" in html:
        return html.replace("</head>", override + "\n</head>", 1)
    return override + html


def render(html_path, pdf_path, browser, timeout=180):
    prof = tempfile.mkdtemp(prefix="sheetprof_")
    url = Path(html_path).resolve().as_uri()
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
           "--user-data-dir=" + prof, "--print-to-pdf=" + str(pdf_path), url]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=timeout)
    finally:
        shutil.rmtree(prof, ignore_errors=True)
    for _ in range(120):
        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 1000:
            return
        time.sleep(0.1)
    raise RuntimeError("渲染失败：没有生成 PDF")


def measure(pdf_path):
    doc = pymupdf.open(str(pdf_path))
    bottoms = []
    for page in doc:
        ys = [b[3] for b in page.get_text("blocks")]
        for img in page.get_images(full=True):
            for rect in page.get_image_rects(img[0]):
                ys.append(rect.y1)
        bottoms.append(round(max(ys), 1) if ys else 0.0)
    h, w = doc[0].rect.height, doc[0].rect.width
    n = doc.page_count
    doc.close()
    return n, bottoms, h, w


def column_bottoms(pdf_path, ncols=3):
    doc = pymupdf.open(str(pdf_path))
    out = []
    for page in doc:
        cols = {}
        w = page.rect.width / float(ncols)
        for b in page.get_text("blocks"):
            mid = (b[0] + b[2]) / 2.0
            k = min(ncols - 1, int(mid // w))
            cols[k] = max(cols.get(k, 0.0), b[3])
        out.append([round(cols.get(i, 0.0), 1) for i in range(ncols)])
    doc.close()
    return out


def gap_info(pdf_path, ncols, limit):
    """返回 (每页各栏底部, 最大栏间差 pt)。最后一页的末栏不计（文末本来就短）。"""
    rows = column_bottoms(pdf_path, ncols)
    gaps = []
    for pi, row in enumerate(rows):
        idx = [i for i, v in enumerate(row) if v > 0]
        if not idx:
            continue
        # 末页：最右侧非空栏是“文末”，允许短，不参与比较
        if pi == len(rows) - 1 and len(idx) > 1:
            idx = idx[:-1]
        mx = max(row[i] for i in idx)
        for i in idx:
            gaps.append(mx - row[i])
    return rows, (round(max(gaps), 1) if gaps else 0.0)


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s).strip()


def visible_chars(html):
    body = re.split(r"<body[^>]*>", html, maxsplit=1)
    text = body[1] if len(body) > 1 else html
    text = re.sub(r"<style[\s\S]*?</style>", "", text)
    text = re.sub(r"<script[\s\S]*?</script>", "", text)
    return len(re.sub(r"\s+", "", strip_tags(text)))


def max_table_cols(html):
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    if not rows:
        return 0
    return max(len(re.findall(r"<t[dh][ >]", r)) for r in rows)


def has_wide_fig(html):
    return ("<svg" in html) or ('class="fig"' in html)


def guess_cols(html):
    """按可见字数粗估栏数：少 → 2 栏，中 → 3 栏，多 → 4 栏。"""
    n = visible_chars(html)
    if n < 3200:
        return 2
    if n < 7000:
        return 3
    return 4


def add_footer(pdf_path, out_path, footer="第 {page} 页 / 共 {pages} 页"):
    doc = pymupdf.open(str(pdf_path))
    n = doc.page_count
    for i, page in enumerate(doc, 1):
        text = footer.format(page=i, pages=n)
        x = max(10.0, (page.rect.width - len(text) * 8) / 2.0)
        page.insert_text((x, page.rect.height - 14), text,
                         fontname="china-s", fontsize=8, color=(0.35, 0.35, 0.35))
    doc.save(str(out_path), deflate=True, garbage=3, clean=True)
    doc.close()


def add_bookmarks(pdf_path, html, out_path):
    titles = [strip_tags(t) for t in re.findall(r"<h2[^>]*>(.*?)</h2>", html, re.S)]
    titles = [t for t in titles if t]
    if not titles:
        shutil.copy(str(pdf_path), str(out_path))
        return
    doc = pymupdf.open(str(pdf_path))
    pages = [re.sub(r"\s+", "", p.get_text("text")) for p in doc]
    toc, start = [], 0
    for t in titles:
        key = re.sub(r"\s+", "", t)[:24]
        found = None
        for i in range(start, len(pages)):
            if key and key in pages[i]:
                found = i
                break
        if found is None:
            continue
        toc.append([1, t, found + 1])
        start = found
    if toc:
        doc.set_toc(toc)
    doc.save(str(out_path), deflate=True, garbage=3, clean=True)
    doc.close()


def subset(pdf_path, out_path):
    """字体子集化 + 压缩；目标被占用时自动改名为 -v2。"""
    doc = pymupdf.open(str(pdf_path))
    toc = doc.get_toc()
    try:
        doc.subset_fonts()
    except Exception:
        pass
    tmp1 = str(out_path) + ".sub1"
    doc.save(tmp1, deflate=True, garbage=4, clean=True)
    doc.close()
    if toc:
        doc = pymupdf.open(tmp1)
        doc.set_toc(toc)
        tmp2 = str(out_path) + ".sub2"
        doc.save(tmp2, deflate=True, garbage=3)
        doc.close()
        os.remove(tmp1)
        try:
            os.replace(tmp2, str(out_path))
            return Path(out_path)
        except PermissionError:
            alt = Path(str(out_path)).with_name(
                Path(out_path).stem + "-v2" + Path(out_path).suffix)
            os.replace(tmp2, str(alt))
            print("[warn] 目标 PDF 被占用，改写为：%s" % alt)
            return alt
    try:
        os.replace(tmp1, str(out_path))
        return Path(out_path)
    except PermissionError:
        alt = Path(str(out_path)).with_name(
            Path(out_path).stem + "-v2" + Path(out_path).suffix)
        os.replace(tmp1, str(alt))
        print("[warn] 目标 PDF 被占用，改写为：%s" % alt)
        return alt


class Fit:
    def __init__(self, html, pad_mm, cols, browser, tmpdir, target, limit,
                 fs_min, fs_start, fs_grow_max, step):
        self.html, self.pad, self.cols = html, pad_mm, cols
        self.browser, self.tmp = browser, tmpdir
        self.target, self.limit = target, limit
        self.fs_min, self.fs_start = fs_min, fs_start
        self.grow_max, self.step = fs_grow_max, step

    def at(self, fs):
        h = self.tmp / ("f_%s_%d.html" % (fs, self.cols))
        p = self.tmp / ("f_%s_%d.pdf" % (fs, self.cols))
        h.write_text(inject_vars(self.html, fs, self.pad, self.cols), encoding="utf-8")
        render(h, p, self.browser)
        n, bottoms, _, _ = measure(p)
        return n, bottoms, h, p

    def run(self):
        fs = self.fs_start
        n, bottoms, h, p = self.at(fs)
        print("[fit] cols=%d start fs=%.2f pages=%d" % (self.cols, fs, n))

        while n > self.target and fs > self.fs_min + 1e-9:
            fs = round(fs - self.step, 2)
            n, bottoms, h, p = self.at(fs)
            print("[fit] cols=%d shrink fs=%.2f pages=%d" % (self.cols, fs, n))

        while n < self.target and fs < self.grow_max - 1e-9:
            fs = round(min(self.grow_max, fs + self.step * 2), 2)
            n, bottoms, h, p = self.at(fs)
            print("[fit] cols=%d grow fs=%.2f pages=%d" % (self.cols, fs, n))

        if n == self.target:
            while fs + self.step <= self.grow_max + 1e-9:
                fs2 = round(fs + self.step, 2)
                n2, b2, h2, p2 = self.at(fs2)
                if n2 == self.target and (b2[-1] if b2 else 0) <= self.limit:
                    fs, n, bottoms, h, p = fs2, n2, b2, h2, p2
                    print("[fit] cols=%d grow-fit fs=%.2f bottom=%.1f"
                          % (self.cols, fs, bottoms[-1]))
                else:
                    break
        return fs, n, bottoms, h, p


def main():
    ap = argparse.ArgumentParser(description="HTML → 一页纸 PDF（自动栏数 + 配平）")
    ap.add_argument("--html", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--template", default=None)
    ap.add_argument("--pad", default=None)
    ap.add_argument("--cols", default="auto", help="auto | 2 | 3 | 4")
    ap.add_argument("--fs", type=float, default=None)
    ap.add_argument("--fit", action="store_true")
    ap.add_argument("--fs-start", type=float, default=8.6)
    ap.add_argument("--fs-grow-max", type=float, default=11.0)
    ap.add_argument("--fs-min", type=float, default=6.5,
                    help="A4 印刷可读下限，默认 6.5pt")
    ap.add_argument("--fs-step", type=float, default=0.05)
    ap.add_argument("--pages", type=int, default=2)
    ap.add_argument("--min-fill-pt", type=float, default=60.0)
    ap.add_argument("--allow-underfill", action="store_true")
    ap.add_argument("--edge", default=None)
    ap.add_argument("--footer", action="store_true")
    ap.add_argument("--bookmarks", action="store_true")
    ap.add_argument("--keep-temp", action="store_true")
    args = ap.parse_args()

    html_path, out_path = Path(args.html), Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html = html_path.read_text(encoding="utf-8")
    chars = visible_chars(html)

    tpl = {}
    if args.template:
        tpl = json.loads(Path(args.template).read_text(encoding="utf-8"))
    pad_mm = None
    if args.pad:
        pad_mm = float(str(args.pad).replace("mm", ""))
    elif tpl:
        pad_mm = tpl.get("pad_mm")
        if pad_mm is None:
            start = tpl.get("content_start_mm_page1")
            top = tpl.get("margins_mm", {}).get("top", 8)
            if start is not None:
                pad_mm = float(start) - float(top)
    if pad_mm is None:
        pad_mm = 81.0
    bottom_margin = float(tpl.get("margins_mm", {}).get("bottom", 6))

    if str(args.cols).lower() == "auto":
        cols = guess_cols(html)
    else:
        cols = int(args.cols)
    cols = max(2, min(4, cols))
    # 宽表格 / 图会撑破窄栏：4 栏最多容纳 3 列表格，否则降到 3 栏
    mtc = max_table_cols(html)
    if cols >= 4 and (mtc >= 4 or has_wide_fig(html)):
        print("[plan] 检测到 %d 列表格或图，4 栏过窄 -> 降为 3 栏" % mtc)
        cols = 3
    print("[plan] chars=%d cols=%d (max_table_cols=%d)" % (chars, cols, mtc))

    browser = find_browser(args.edge)
    tmpdir = Path(tempfile.mkdtemp(prefix="sheetbuild_"))
    try:
        probe = tmpdir / "probe.html"
        probe.write_text(inject_vars(html, args.fs or 8.0, pad_mm, cols), encoding="utf-8")
        probe_pdf = tmpdir / "probe.pdf"
        render(probe, probe_pdf, browser)
        _, _, page_h, page_w = measure(probe_pdf)
        limit = page_h - bottom_margin / 25.4 * 72.0 - 2.0

        if args.fit:
            def attempt(c):
                f = Fit(html, pad_mm, c, browser, tmpdir, args.pages, limit,
                        args.fs_min, args.fs_start, args.fs_grow_max, args.fs_step)
                fs_, n_, b_, h_, p_ = f.run()
                last_ = b_[-1] if b_ else 0
                first_ = b_[0] if b_ else 0
                return {
                    "cols": c, "fs": fs_, "n": n_, "bottoms": b_, "h": h_, "p": p_,
                    "too_long": n_ > args.pages,
                    "under": (n_ < args.pages) or (last_ < limit - args.min_fill_pt)
                             or (first_ < limit - 80),
                }

            cur = attempt(cols)
            # 内容过多：加栏再试
            while cur["too_long"] and cur["cols"] < 4:
                cur = attempt(cur["cols"] + 1)
            # 内容不足：减栏再试
            while cur["under"] and cur["cols"] > 2 and not cur["too_long"]:
                cur = attempt(cur["cols"] - 1)
            # 字号偏小（<7.8）：试少一栏，若字号明显变大就采纳（更易读）
            if (not cur["too_long"]) and cur["fs"] < 7.8 and cur["cols"] > 2:
                alt = attempt(cur["cols"] - 1)
                if (not alt["too_long"]) and alt["fs"] > cur["fs"] + 0.05:
                    cur = alt
            cols = cur["cols"]
            result = (cur["fs"], cur["n"], cur["bottoms"], cur["h"], cur["p"],
                      cur["too_long"], cur["under"])

        else:
            fs = args.fs or 8.0
            h_path = tmpdir / "manual.html"
            p_path = tmpdir / "manual.pdf"
            h_path.write_text(inject_vars(html, fs, pad_mm, cols), encoding="utf-8")
            render(h_path, p_path, browser)
            n, bottoms, _, _ = measure(p_path)
            last = bottoms[-1] if bottoms else 0
            first = bottoms[0] if bottoms else 0
            result = (fs, n, bottoms, h_path, p_path, n > args.pages,
                      (n < args.pages) or (last < limit - args.min_fill_pt))

        fs, n, bottoms, h_path, p_path, too_long, underfill = result
        if too_long:
            print("[FAIL] 内容过多：%d 栏、缩到 %.2fpt 仍有 %d 页，需要删内容" % (cols, fs, n))
            return 3
        if fs < 7.0:
            print("[warn] 字号 %.2fpt 已接近 A4 印刷可读极限（下限 %.1f）" % (fs, args.fs_min))

        if underfill and not args.allow_underfill:
            print("[UNDERFILL] cols=%d pages=%d last=%.1f limit=%.1f first=%.1f"
                  % (cols, n, bottoms[-1] if bottoms else 0, limit, bottoms[0] if bottoms else 0))
            print("[UNDERFILL] 先加内容（公式条件/例题数字/证明关键步/易错点/小图），"
                  "不要靠缩字号；确实无法再加时用 --allow-underfill。")

        cols_report, gap_pt = gap_info(p_path, cols, limit)
        s1 = tmpdir / "s1.pdf"; shutil.copy(str(p_path), str(s1))
        s2 = tmpdir / "s2.pdf"
        add_footer(s1, s2) if args.footer else shutil.copy(str(s1), str(s2))
        s3 = tmpdir / "s3.pdf"
        add_bookmarks(s2, html, s3) if args.bookmarks else shutil.copy(str(s2), str(s3))
        out_path = subset(s3, out_path)

        report = {
            "chars": chars, "cols": cols, "fs": fs, "pad_mm": pad_mm,
            "pages": n, "page_bottoms_pt": bottoms,
            "column_bottoms_pt": cols_report, "column_gap_pt": gap_pt,
            "has_gap": bool(gap_pt > 60), "limit_pt": round(limit, 1),
            "underfill": bool(underfill),
            "html": str(html_path),
        }
        Path(str(out_path) + ".build.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        if gap_pt > 60:
            print("[GAP] 栏间最大差 %.0fpt：先补内容（二级结论/解题步骤/例题/小图），"
                  "或减少栏数；不要靠拉大字号掩盖。" % gap_pt)
        print("[done] chars=%d cols=%d fs=%.2f pad=%smm pages=%d gap=%.0fpt size=%.1fKB -> %s"
              % (chars, cols, fs, pad_mm, n, gap_pt, out_path.stat().st_size / 1024.0, out_path))
        return 2 if underfill else 0
    finally:
        if not args.keep_temp:
            shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
