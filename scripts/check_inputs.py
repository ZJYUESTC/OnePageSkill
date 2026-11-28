#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_inputs.py — 开工前盘点材料，缺什么就提醒用户，不要硬做。

用法：
    python scripts/check_inputs.py --dir ./材料
    python scripts/check_inputs.py --dir ./材料 --out inputs.json

输出：
    找到的类别（课件 / 考纲 / 往年题 / 模板）、文件清单、
    缺失项，以及“建议向用户提的问题”（带默认值）。
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

EXTS = {".pdf", ".pptx", ".ppt", ".docx", ".doc", ".jpg", ".jpeg", ".png", ".webp"}

CATEGORIES = {
    "courseware": [r"课件", r"课程", r"讲义", r"lecture", r"slides", r"chapter", r"第\s*\d+\s*章"],
    "syllabus": [r"大纲", r"考纲", r"范围", r"题型", r"syllabus", r"scope"],
    "past_exam": [r"真题", r"往年", r"试卷", r"期末", r"模拟", r"exam", r"past"],
    "template": [r"模板", r"预备纸", r"答题纸", r"template", r"答题卡"],
}


def classify(name):
    low = name.lower()
    if "速查" in name or "cheat" in low:
        return []   # 自己的成品不算模板
    hits = []
    for cat, pats in CATEGORIES.items():
        for p in pats:
            if re.search(p, low):
                hits.append(cat)
                break
    return hits


def pdf_pages(path):
    try:
        import pymupdf
        doc = pymupdf.open(str(path))
        n = doc.page_count
        doc.close()
        return n
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=".", help="材料目录")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    root = Path(args.dir)
    files = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in EXTS]

    found = {k: [] for k in CATEGORIES}
    unknown = []
    for p in files:
        cats = classify(p.name)
        if not cats:
            pages = pdf_pages(p) if p.suffix.lower() == ".pdf" else None
            if pages and pages >= 20:
                cats = ["courseware"]     # 页数多的 PDF 默认当课件
            else:
                unknown.append(p.name)
        for c in cats:
            found[c].append(str(p.relative_to(root)))

    missing = [k for k, v in found.items() if not v]

    questions = []
    if "courseware" in missing:
        questions.append({
            "need": "课件",
            "ask": "请把整门课的课件（PDF/PPT）发我，或告诉我只考哪几章。",
            "why": "没有课件就无法确定知识范围；我不会凭空编内容。",
            "blocking": True,
        })
    if "syllabus" in missing:
        questions.append({
            "need": "考试范围/题型",
            "ask": "有考试范围或题型说明吗？没有的话我按“概念 + 公式 + 题型模板”默认结构排。",
            "why": "有范围能按考点加权；没有就按课件重复度与例题使用情况推断。",
            "blocking": False,
        })
    if "template" in missing:
        questions.append({
            "need": "模板纸",
            "ask": "用默认的电子科大《开卷考试预备纸》吗？如果是别的学校，请发一张空白模板扫描件。",
            "why": "模板决定正文起始位置与印章避让；用错模板会压到表头。",
            "blocking": False,
        })
    if "past_exam" in missing:
        questions.append({
            "need": "往年题",
            "ask": "有往年真题吗？有的话我按高频考点加权，没有就按课件推断。",
            "why": "往年题是最高权重的证据，能显著改变取舍。",
            "blocking": False,
        })

    result = {
        "dir": str(root.resolve()),
        "files": len(files),
        "found": {k: v for k, v in found.items()},
        "unknown_files": unknown,
        "missing": missing,
        "blocking_missing": [q["need"] for q in questions if q["blocking"]],
        "questions": questions,
        "next": ("先向用户确认 blocking 项，再开工；非 blocking 项用默认值并在交付时说明。"
                 if any(q["blocking"] for q in questions)
                 else "材料齐全，可以直接开工。"),
    }

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0 if not result["blocking_missing"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
