# OnePageSkill

把一门课的课件压成 **A4 正反两面**、能带进考场的开卷速查纸。

默认模板为电子科技大学《开卷考试预备纸》：第 1 页从“注意事项”下方起排，避开姓名栏与右上角红章；第 2 页整页利用。成品为白底黑字、连续编号、带小图与例题数字的 2 页 PDF，同时保留可改的 HTML 与一键重建参数。

## 能力

- **内容组织**：按“考纲证据 × 可考性 × 难记度 ÷ 篇幅”排序，自动决定定义、公式、题型模板、证明、易错点、数值速查的篇幅。
- **版式**：栏数按知识总量在 2/3/4 之间自动选择；字号自动配平（下限 6.5pt）；同页各栏底部高差控制在 60pt 以内。
- **模板避让**：内置电子科大模板扫描件与实测参数；`overlay_check.py` 把成品叠到模板上，安全线与印章区零墨点才算通过。
- **换模板**：`measure_template.py` 测出新模板的正文起始位置与印章框，构建时直接套用。
- **可复现**：固定字号/栏数/边距即可重建；`compare_pdfs.py` 以页数、文字相似度、页面底部位置、墨迹分布四项指标验收。
- **输入把关**：`check_inputs.py` 盘点课件、考纲、往年题、模板四类材料；缺课件时先向用户确认范围，再开工。

## 快速开始

```bash
# 0) 盘点材料
python scripts/check_inputs.py --dir ./材料 --out work/inputs.json

# 1) 抽取课件文字（用于定位知识点页码）
python scripts/extract_slides.py --input "材料/*.pdf" --out work/slides.jsonl

# 2) 写 HTML：从 assets/sheet_template.html 起步
#    :root { --fs: 8.0pt; --pad: 81mm; --cols: 3 }

# 3) 自动选栏数 + 配平字号，输出 PDF
python scripts/build_sheet.py --html work/sheet.html --out out/一页纸.pdf --fit

# 4) 叠印校验：确认未压表头与印章
python scripts/overlay_check.py --pdf out/一页纸.pdf \
    --template assets/templates/uestc-openbook-prep.jpg \
    --page 1 --safe-y-mm 89 --allow-band 0,3,140,18 --out out/overlay.png

# 5) 固定参数重建并对比，验收可复现性
python scripts/build_sheet.py --html work/sheet.html --out out/rebuild.pdf \
    --fs 7.45 --pad 81mm --cols 3
python scripts/compare_pdfs.py --a out/一页纸.pdf --b out/rebuild.pdf --out out/diff.json
```

## 规则

| 项 | 规则 |
|---|---|
| 栏数 | 2/3/4 按可见字数自动选择；含 4 列以上表格或图时用 3 栏 |
| 字号 | 自动配平，下限 6.5pt（A4 印刷可读极限），常规落在 7.4–9pt |
| 页数 | 固定 2 页：内容不足先补内容，超过 2 页才缩字号 |
| 留白 | 同页各栏底部高差 ≤ 60pt；末页末栏可短 |
| 颜色 | 白底黑字，标题用粗体 + 细黑下划线，无实心色块 |
| 页码 | 不加页码 |
| 模板 | 默认电子科大预备纸；用户上传模板时以用户模板为准 |
| 顶部速查 | 每行占满可用宽度（≤ 印章 x_min − 8mm），边框线同步限宽 |
| 结构 | 全文连续编号；先概念/公式，再题型模板、证明、易错点 |

## 工作流

1. **盘点**：`check_inputs.py` 判断材料是否齐全，缺课件时先确认考试范围。
2. **抽取**：`extract_slides.py` 导出每页文字，定位公式、定理、例题所在页。
3. **取舍**：按 `references/priority-model.md` 的 E4–E1 证据打分，排定篇幅。
4. **排版**：三栏密排，公式用衬线 + 上下标，表格 0.5pt 细线，图用内联 SVG。
5. **构建**：`build_sheet.py --fit` 自动配平，输出 PDF 与 `build.json`。
6. **校验**：`overlay_check.py` 叠印验模板避让；`compare_pdfs.py` 验可复现。
7. **交付**：PDF + `sheet.html` + 重建命令。

## 目录

```
SKILL.md                  技能主文档（工作流、规则、约束）
references/
  pipeline.md             流水线与验收标准
  templates.md            默认模板参数、自定义模板
  template-onboarding.md  新模板测量流程
  input-gate.md           材料盘点与提问规则
  layout-rules.md         栏数/字号/公式/表格/图/速查规则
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
  build_sheet.py          HTML→PDF、栏数与字号配平、书签、字体子集
  overlay_check.py        叠印校验（安全线、允许带、墨带报告）
  measure_template.py     模板可用区测量
  extract_slides.py       课件文字抽取
  check_inputs.py         开工前盘点材料
  compare_pdfs.py         两次结果对比
evals/
  smoke_test.py           端到端冒烟测试
```

## 环境

- Python 3.9+，依赖 `pymupdf`、`Pillow`；
- Chromium 内核浏览器（Edge 或 Chrome）；
- 系统自带中文字体（Microsoft YaHei / PingFang SC / Noto Sans SC）。

## 自测

```bash
python evals/smoke_test.py
```

生成一份示例内容，跑完整配平流程，校验页数、字号下限与栏间留白。

## 实测

一份 7300 字的课程速查：3 栏、7.45pt、2 页，第 1 页 823pt / 第 2 页 808pt（可用区 825pt），栏间最大差 19pt；叠印校验 `safe_zone_ink = 0`、`seal_zone_ink = 0`；固定参数重建后文字相似度 1.0、页面底部差 0pt、墨迹差 0%。

## 许可

MIT
