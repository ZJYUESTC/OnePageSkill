# OnePageSkill

一页纸开卷生成 skill：把一门课的课件压成 **A4 正反两面**、能带进考场的速查纸。

- **默认模板**：电子科技大学《开卷考试预备纸》（模板扫描件与实测参数已内置，第 1 页自动避开表头、姓名栏、红章）；
- **换学校**：上传本校模板扫描件，`measure_template.py` 自动测出正文起始位置与印章框；
- **不绑定学科**：内容全部来自用户课件，脚本只负责排版、配平与校验；
- **可复现**：`sheet.html` + `build_sheet.py` + 参数 JSON，一条命令重建；`compare_pdfs.py` 验收“几乎一样”。

## 快速开始

```bash
# 0) 盘点材料（缺课件会阻塞，缺考纲/模板给默认值）
python scripts/check_inputs.py --dir ./材料 --out work/inputs.json

# 1) 抽课件文字（可选，用于定位知识点页码）
python scripts/extract_slides.py --input "材料/*.pdf" --out work/slides.jsonl

# 2) 写 HTML（从 assets/sheet_template.html 起步）
#    关键变量：:root{ --fs:8.0pt; --pad:81mm; --cols:3 }

# 3) 自动选栏数 + 配平字号
python scripts/build_sheet.py --html work/sheet.html --out out/一页纸.pdf --fit

# 4) 叠印校验：确认没压模板表头/印章
python scripts/overlay_check.py --pdf out/一页纸.pdf \
    --template assets/templates/uestc-openbook-prep.jpg \
    --page 1 --safe-y-mm 89 --allow-band 0,3,140,18 --out out/overlay.png

# 5) 可复现验收：用固定参数重建并对比
python scripts/build_sheet.py --html work/sheet.html --out out/rebuild.pdf \
    --fs 7.45 --pad 81mm --cols 3
python scripts/compare_pdfs.py --a out/一页纸.pdf --b out/rebuild.pdf --out out/diff.json
```

## 规则要点

| 项 | 规则 |
|---|---|
| 栏数 | 2/3/4 按知识总量自动选；有宽表格或图时最多 3 栏 |
| 字号 | ≥ 6.5pt（A4 印刷可读极限），优先 7pt 以上 |
| 页数 | 正好 2 页；不足优先加内容，超过才缩字号 |
| 留白 | 同页栏底差 ≤ 60pt；末页末栏可短 |
| 颜色 | 白底黑字，不用深色实心块 |
| 页码 | **不加页码** |
| 模板 | 默认电子科大；用户上传则以用户模板为准 |
| 顶部速查 | 单行占满可用宽度（≤ 印章 x_min − 8mm），边框线同步限宽 |

## 目录

```
SKILL.md                  技能主文档（工作流、规则、约束）
references/
  pipeline.md             完整流水线与验收标准
  templates.md            默认模板参数、自定义模板
  template-onboarding.md  新模板 5 分钟测量流程
  input-gate.md           材料不全时的盘点与提问规则
  layout-rules.md         栏数/字号/公式/表格/图/速查块规则
  priority-model.md       内容优先级打分（E4–E1）
  reproducibility.md      可复现性与验收容差
  qa-checklist.md         交付前检查表
  troubleshooting.md      常见问题
assets/
  sheet.css               A4 多栏黑白样式
  sheet_template.html     HTML 骨架
  default_template.json   电子科大模板参数
  templates/
    uestc-openbook-prep.jpg        模板扫描件
    uestc-openbook-prep.spec.json  实测参数
scripts/
  build_sheet.py          HTML→PDF、栏数/字号配平、书签、字体子集
  overlay_check.py        叠印校验（安全线 + 允许带 + 墨带报告）
  measure_template.py     模板可用区测量
  extract_slides.py       课件文字抽取
  check_inputs.py         开工前盘点材料
  compare_pdfs.py         两次结果对比
evals/
  smoke_test.py           端到端冒烟测试（需要本机 Edge/Chrome）
```

## 依赖

- Python 3.9+，`pymupdf`、`Pillow`；
- Chromium 内核浏览器（Edge 或 Chrome）。

## 自测

```bash
python evals/smoke_test.py
```

会生成一份“假课程”内容，跑完整配平流程，断言：正好 2 页、无 UNDERFILL、无栏间大洞。

## 许可

MIT
