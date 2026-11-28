---
name: onepage-openbook-sheet
description: 当用户要为一门课做“一页纸开卷速查/开卷纸/cheat sheet”（A4 正反两面、可带进考场）时使用。默认按电子科技大学《开卷考试预备纸》模板排版：第 1 页自动避开表头、姓名栏和红色印章，从“注意事项”下方开始；第 2 页整面利用；成品为白底黑字、连续编号、含小图的 2 页 PDF。用户上传了别的模板纸则以用户模板为准。用户提供完整课件/PPT 时直接端到端生成，不要反复追问。
---

# 一页纸开卷速查生成器

把一门课的课件（PPT/PDF）压缩成 **A4 正反两面**、能带进考场的速查纸。默认模板是电子科技大学《开卷考试预备纸》；核心能力是：

1. 从课件里**挖出所有会考的公式、定义、定理、例题结果**；
2. 在**给定模板的可用区域**里排成 3 栏密排（白底黑字、无实心色块）；
3. 用**字号自动配平**把内容压到正好 2 页、且两页都排满；
4. 用**叠印校验**确认没有压到模板的表头、姓名栏、红章；
5. 交付 PDF + 可改的 HTML 源 + 一键重建脚本。

本技能不绑定任何学科：所有学科知识都来自用户课件，脚本只负责“排版—配平—校验”。

## 何时使用

- “帮我把这门课做成一页纸/开卷纸/cheat sheet/速查表”
- “这些东西要压到正反两面 A4”
- “按我们学校的开卷纸模板排”
- 用户给了课件 PDF/PPT + 考试范围/题型，要求“能带进考场”

## 输入

| 输入 | 必需 | 说明 |
|---|---|---|
| 课件 PDF/PPT（全部章节） | 是 | 文字、公式、例题都要扫一遍；PPT 转 PDF 后按页抽文字 |
| 考试范围 / 题型 / 分值 | 建议 | 决定取舍与排序；没有就按“概念+公式+三类大题”默认结构 |
| 模板纸（扫描图或空白 PDF） | 可选 | 不给就用默认的电子科大模板 |
| 特殊要求 | 可选 | 单/双面、字号下限、是否要图、是否要数值速查 |

**默认行为**：用户给了完整课件就直接开做，不要问“要不要包含第 X 章”这类问题；只有在模板明显不是 A4、或用户明确说“不要图/要彩印”时才确认。

## 开工前先盘点：材料不全就提醒，不要硬做

```bash
python scripts/check_inputs.py --dir ./材料 --out work/inputs.json
```

脚本会把材料分成四类（课件 / 考纲 / 往年题 / 模板），并给出“缺什么、该问什么”。

| 缺失 | 是否阻塞 | 处理 |
|---|---|---|
| 课件（或缺章节范围） | **阻塞** | 必须问：整门课还是只考某几章；没有内容来源不能生成 |
| 考纲 / 题型 | 不阻塞 | 默认按“概念 + 公式 + 题型模板”，交付时说明 |
| 往年题 | 不阻塞 | 默认按课件重复度与例题推断 |
| 模板纸 | 不阻塞 | 默认电子科大预备纸；用户说是别的学校就请其发扫描件 |

**提问规则**：一次问完（≤3 个），每个都带默认值，说明“为什么问”；用户不答就按默认走，并在交付时列出假设。

**红线**：不编造课件里没有的内容；不假装覆盖没给的章节；不猜模板的禁区（必须实测/叠印）；不把“了解”写成“掌握”凑版面。

详见 `references/input-gate.md`。

## 默认模板（电子科技大学开卷考试预备纸）

模板特征（详见 `references/templates.md`）：

- A4 纵向，第 1 页顶部有：标题“××大学开卷考试预备纸”、姓名/班级/学号/专业/学院（盖章）栏、右上角**红色印章**、下方“注意事项”段落；
- 第 1 页正文必须从**注意事项最后一行之下**开始（默认 `content_start_mm ≈ 89`，可用 `measure_template.py` 实测）；
- 右上角印章区域（约 `x > 145mm, y < 60mm`）不能落任何墨；
- 第 2 页是空白背面，整页可用（页边距 6–8mm）。

模板扫描件与实测参数已内置，**不需要用户再上传**：

```
assets/templates/uestc-openbook-prep.jpg          # 模板扫描件
assets/templates/uestc-openbook-prep.spec.json    # 实测参数
assets/default_template.json                      # 构建脚本读取的参数
```

实测（150dpi 自动测量）：

```
表头墨迹末端 85.0mm；建议正文起始 88.0mm；实际采用 89.0mm，pad = 81mm
红色印章框 x 148.7–192.4mm，y 14.4–57.0mm
```

禁区三块：标题+身份栏（y≈20–55）、右上红章（x≥148.7, y≤57）、注意事项（y≈62–85）。速查块右端必须 <140mm，**边框线也要限宽**（否则一条细线横穿印章）。

## 工作流（7 步）

### 1. 抽取课件内容

```bash
python scripts/extract_slides.py --input "课件/*.pdf" --out work/slides.jsonl --images-dir work/pages --dpi 110
```

得到每页文字 + 需要引用的图页。逐章读，整理成“知识点清单”：

- 定义、公式、定理（含条件与结论）、性质；
- 每类题的标准解法步骤；
- 例题的**最终数字结果**（用于自检与速查）；
- 老师强调的“必考/易错”。

### 2. 对齐考试范围

若用户给了范围/题型：把清单按“必考 → 常考 → 了解”排序，必考内容给足篇幅，了解级压成一行。没有范围就按“概念 30% + 公式/定理 40% + 题型模板 30%”。

### 3. 写 HTML（密排三栏）

从 `assets/sheet_template.html` 起步，样式用 `assets/sheet.css`：

```html
<style>
  :root{ --fs:8.0pt; --pad:81mm }   /* 构建脚本会覆盖这两个变量 */
  body{ font-size:var(--fs) }
  .pad{ height:var(--pad) }          /* 第 1 页让位模板表头 */
</style>
<body>
  <div class="qr">…顶部速查（≤3 行）…</div>
  <div class="pad"></div>
  <div class="cols"> …正文各节… </div>
</body>
```

规则见 `references/layout-rules.md`，要点：

- **连续编号**：全文 `1,2,3…` 从第一页编到第二页，不重置；
- **白底黑字**：标题用粗体 + 细黑下划线，不要深色实心块、不要彩色底纹；
- **公式用等宽/衬线 + 上下标**，不要贴图片公式；
- **表格**用 0.5pt 黑细线；**图**用内联 SVG 黑白线条（≤60mm 宽、≤28mm 高）；
- 重要内容给“一行结论 + 一行推导”，不要长篇证明。

### 4. 构建并自动配平字号

```bash
python scripts/build_sheet.py --html work/sheet.html --out out/一页纸.pdf \
    --template assets/default_template.json --fit
```

配平规则（脚本内实现）：

- **栏数不写死**：`--cols auto` 按可见字数在 2/3/4 栏里选（<3500 字 2 栏，3500–7000 3 栏，>7000 4 栏）；内容偏多/偏少会自动换一档重试。定稿时写死 `--cols`；
- **字号下限 6.5pt**（A4 印刷可读极限），优先 7pt 以上；低于 7pt 会提示；
- **超过 2 页** → 缩字号（唯一需要缩字号的场景），仍超则报 `TOO_LONG`；
- **不足 2 页 / 第 2 页很空** → 先放大字号撑满；仍不满报 `UNDERFILL`，**回去加内容**；
- **正好 2 页** → 在不超过页数的前提下把字号放到最大；
- **栏间差 > 60pt** → 报 `[GAP]`：先补内容（二级结论/解题步骤/例题/小图），或减少栏数，不要靠拉大字号掩盖。

`UNDERFILL` 时按 `references/priority-model.md` 第 5 节加内容：补公式条件 → 补例题数字 → 补证明关键步 → 补易错点 → 补小图。确认加够后重跑；只有内容确实无法再加时才用 `--allow-underfill` 强制输出。

### 5. 叠印校验（关键）

把成品第 1 页叠到你模板的扫描图上，确认没压表头/印章：

```bash
python scripts/overlay_check.py --pdf out/一页纸.pdf \
    --template assets/templates/uestc-openbook-prep.jpg \
    --page 1 --safe-y-mm 89 --allow-band 0,3,140,18 --out out/overlay.png
```

- `--allow-band` 放行顶部速查块占用的空白带（x<140mm、y 3–18mm）；
- 输出 `safe_zone_ink`（扣掉允许带后安全线以上的墨点数，必须为 0）；
- 输出 `ink_bands_above_safe`：每条墨带的 y 范围与最右端 x（mm），一眼看出是压了印章还是压了表头。

### 6. 自定义模板（用户上传新模板时）

**以用户模板为准**，5 步摸清参数（详见 `references/template-onboarding.md`）：

1. **尺寸**：`pymupdf.open(t).page.rect` 是不是 210×297mm；不是就改 `@page size`；
2. **测量**：`measure_template.py` 得到表头末端与印章框；
3. **pad**：`pad = suggested_content_start_mm − margin_top`，再多留 1–2mm；
4. **限宽**：速查块 `x_max = 印章 x_min − 8mm`，边框线一起限；
5. **复核**：`overlay_check.py --allow-band`，`safe_zone_ink` 必须为 0。

```bash
python scripts/measure_template.py --template 用户模板.pdf --out work/template.json
python scripts/build_sheet.py --html work/sheet.html --out out/一页纸.pdf \
    --template work/template.json --pad <pad>mm --fit
python scripts/overlay_check.py --pdf out/一页纸.pdf --template 用户模板.pdf \
    --page 1 --safe-y-mm <start> --allow-band 0,3,<x_max>,18 --out out/overlay.png
```

### 7. 交付

- PDF 命名：`<课程名>开卷速查（黑白·预备纸版）.pdf`；
- 同时保留 `work/sheet.html` 与构建命令（发一份 `rebuild.md` 或在回复里给命令），保证**改字后能一键重出**；
- 用 `present` 交付 PDF；回复里说明：字号、栏数、两页填充位置、放行了哪些内容、打印注意事项（100%、双面短边翻）；
- 终稿用 `build.json` 里的固定参数重建（不要用 `--fit`），并跑一次对比：

  ```bash
  python scripts/compare_pdfs.py --a golden.pdf --b rebuild.pdf --out diff.json
  ```

  `PASS`（文字相似度 ≥0.995、底部差 ≤3pt、墨迹差 ≤1%）才算“几乎一样”。

## 内容取舍规则

排序不看“重要不重要”，看**命中证据 × 可考性 × 难记度 ÷ 篇幅**。证据分四级（详见 `references/priority-model.md`）：

| 证据 | 来源 | 权重 |
|---|---|---|
| E4 | 考纲/题型逐条列出、老师说必考 | 4 |
| E3 | 例题/往年题实际用到 | 3 |
| E2 | 课件多章重复、小结/复习页 | 2 |
| E1 | 只出现一次、背景介绍 | 1 |

**按用户给了什么决定权重来源**：

- 只给课件：靠“跨章重复 + 例题使用 + 小结页”打分，E3/E2 为主；
- 给了考纲/题型：考纲条目直接 E4，“了解”级最多半行；
- 给了往年题：反复考的升 E4，只考过一次的 E3；
- 给了老师强调：单独一行“必考/易错”。

**篇幅不够时按序删**：背景 → 只出现一次的名词 → 重复例题 → 证明中间步 → 低频公式 → 图 → 最后才降字号。

**排不满时按序加**（不要放大字号硬撑）：公式条件 → 例题数字 → 证明关键步 → 易错点 → 小图 → 单位/量纲。

## 硬性约束

- **不编造**：所有公式、定理、数字必须来自课件/教材；例题数字要重算一遍再写。
- **正好 2 页**：少于 2 页说明没排满，回去加内容或放大字号；多于 2 页就删内容或缩字号。
- **不压模板墨迹**：表头、姓名栏、印章、页脚一律让开。
- **白底黑字**：不出现深色实心块、彩色高亮；灰阶只用于极淡的辅助线。
- **不加页码**：开卷纸不需要页码，`--footer` 默认关闭，也不要手写页码。
- **顶部速查单行**：每行都用满可用宽度（≤ 印章 x_min − 8mm），不提前换行；下边框线与文字一起限宽，叠印后该区域不得压章。
- **可复现**：HTML + 脚本 + 命令必须能重建出同一个 PDF。

## 参考文件

| 文件 | 内容 |
|---|---|
| `references/pipeline.md` | 完整流水线、目录结构、迭代策略、度量方法 |
| `references/templates.md` | 内置模板资产与实测参数、自定义模板、印章避让、页边距 |
| `references/template-onboarding.md` | 用户上传新模板时的 5 分钟测量流程（尺寸→表头→印章→pad→复核） |
| `references/input-gate.md` | 材料不全时的盘点与提问规则（阻塞/默认/红线） |
| `references/layout-rules.md` | 三栏密排、字号、公式、表格、SVG 图、编号、速查块 |
| `references/priority-model.md` | 内容优先级打分（E4–E1）、按材料类型定权、超页删/不满加的顺序 |
| `references/reproducibility.md` | 可复现性：固定参数、验收容差、基准对比 |
| `references/qa-checklist.md` | 交付前逐项检查表 |
| `references/troubleshooting.md` | Edge 路径、文件占用、字体子集、中文斜体、溢出、打印裁切 |
| `assets/sheet.css` | 可直接用的 A4 三栏黑白样式 |
| `assets/sheet_template.html` | HTML 骨架（含 `--fs`/`--pad` 变量） |
| `assets/default_template.json` | 电子科大模板参数 |
| `scripts/build_sheet.py` | HTML→PDF、字号配平、页脚、书签、字体子集 |
| `scripts/overlay_check.py` | 叠印校验（是否压表头/印章） |
| `scripts/measure_template.py` | 自定义模板的可用区测量 |
| `scripts/extract_slides.py` | 课件 PDF 抽文字/渲染页面 |
| `scripts/check_inputs.py` | 开工前盘点材料，输出缺失项与提问建议 |
| `scripts/compare_pdfs.py` | 两次生成结果对比（可复现性验收） |
| `evals/smoke_test.py` | 端到端冒烟测试（需要本机 Edge） |
