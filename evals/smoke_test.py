#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
smoke_test.py — 端到端冒烟测试（需要本机 Edge/Chrome）。

生成一份“假课程”内容（无学科含义），跑 build_sheet.py --fit，
断言：正好 2 页、没有被判 UNDERFILL、build.json 生成。

    python evals/smoke_test.py
返回码 0 = PASS。
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "scripts" / "build_sheet.py"

CSS = """
@page { size: A4; margin: 8mm 6.5mm 6mm 6.5mm; }
:root { --fs: 8.0pt; --pad: 81mm; }
body { font-family: "Microsoft YaHei", sans-serif; font-size: var(--fs); line-height:1.30; margin:0; }
.pad { height: var(--pad); }
.cols { column-count:3; column-gap:3mm; column-rule:.35px solid #000; }
.sec { break-inside: avoid; margin:0 0 .85mm; }
h2 { font-size: calc(var(--fs) + .15pt); margin:0 0 .5mm; padding-bottom:.3mm;
     border-bottom:.9px solid #000; break-after:avoid; }
.row { margin:0 0 .26mm; text-indent:-2.3mm; padding-left:2.3mm; }
.k { font-weight:700; }
table { border-collapse:collapse; width:100%; font-size:calc(var(--fs) - .7pt); }
th,td { border:.5px solid #000; padding:.15mm .4mm; text-align:center; }
"""


def make_html(sections=14, rows=6):
    parts = ["<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>",
             "<style>%s</style></head><body>" % CSS,
             "<div class='qr'>速查 示例 3.14｜2.72｜1.41</div>",
             "<div class='pad'></div>", "<div class='cols'>"]
    for i in range(1, sections + 1):
        parts.append("<section class='sec'><h2>%d　示例知识点 %d</h2>" % (i, i))
        for j in range(rows):
            parts.append(
                "<div class='row'><span class='k'>■</span> 这是第 %d 节第 %d 条示例内容，用来填充版面，"
                "检验三栏密排与自动配平是否正常工作，包含公式 X = a + b × c 与结论。</div>" % (i, j + 1))
        if i % 7 == 0:
            parts.append("<table><tr><th>符号</th><th>含义</th><th>取值</th></tr>"
                         "<tr><td>A</td><td>示例</td><td>1</td></tr></table>")
        parts.append("</section>")
    parts.append("</div></body></html>")
    return "\n".join(parts)


def main():
    with tempfile.TemporaryDirectory(prefix="sheetsmoke_") as td:
        td = Path(td)
        html = td / "sheet.html"
        out = td / "out.pdf"
        html.write_text(make_html(), encoding="utf-8")

        cmd = [sys.executable, str(BUILD), "--html", str(html), "--out", str(out),
               "--fit", "--fs-start", "8.6",
               "--fs-grow-max", "10.5", "--fs-min", "7.2"]
        print("[cmd]", " ".join(cmd))
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        print(r.stdout[-3000:])
        if r.stderr.strip():
            print("[stderr]", r.stderr[-1500:])

        if "usage:" in r.stderr:
            print("FAIL: 参数错误（脚本接口变了？）")
            return 1
        if r.returncode == 2:
            print("FAIL: 被判 UNDERFILL（测试内容不足以填满 2 页，调大 make_html 的 rows/sections）")
            return 1
        if r.returncode == 3:
            print("FAIL: 内容过多（调小 make_html 的 rows/sections）")
            return 1
        if r.returncode != 0:
            print("FAIL: build_sheet.py 返回 %d" % r.returncode)
            return 1

        if not out.exists() or out.stat().st_size < 1000:
            print("FAIL: 没有生成 PDF")
            return 1

        import pymupdf
        doc = pymupdf.open(str(out))
        pages = doc.page_count
        doc.close()

        report_path = Path(str(out) + ".build.json")
        if not report_path.exists():
            print("FAIL: 没有生成 build.json")
            return 1
        report = json.loads(report_path.read_text(encoding="utf-8"))
        print("[report]", json.dumps(report, ensure_ascii=False))

        if pages != 2:
            print("FAIL: 页数 = %d，期望 2" % pages)
            return 1
        if report.get("underfill"):
            print("FAIL: underfill=True")
            return 1

        print("PASS: 2 页，fs=%.2f，%.1f KB" % (report["fs"], out.stat().st_size / 1024))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
