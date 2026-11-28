# 新模板上手：5 分钟摸清参数

用户上传一张模板纸（扫描图或空白 PDF）时，按下面顺序走，不要凭感觉设边距。

## 第 0 步：确认页面尺寸

```bash
python - <<'PY'
import pymupdf
d = pymupdf.open("用户模板.pdf")
print(d[0].rect)          # 595×842 ≈ A4；其它尺寸要改 @page
PY
```

- A4：210×297mm（595×842pt）→ 直接用默认边距；
- Letter / B5 / 其它：在 HTML 的 `@page { size: ... }` 改掉，并重算 mm 坐标。

## 第 1 步：自动测量

```bash
python scripts/measure_template.py --template 用户模板.pdf --out work/template.json --margin-mm 3
```

得到：

| 字段 | 含义 | 怎么用 |
|---|---|---|
| `header_ink_end_mm` | 表头（含说明文字）最后一行墨迹 | 正文不能高于它 |
| `suggested_content_start_mm` | 建议起始位置（+3mm） | `pad` 的来源 |
| `seal_bbox_mm` | 红色印章框 | 速查块/正文都要让开 |
| `page_mm` | 页面尺寸 | 校验是否 A4 |

## 第 2 步：算 pad

```
pad = suggested_content_start_mm − margins_mm.top
```

例：`88 − 8 = 80mm`。**宁可多留 1–2mm**：取 `pad = 实测 + 1`。

## 第 3 步：限制速查块

- 速查块放在表头**上方的空白带**时：`y` 取 `4–17mm`，`x` 上限 = `seal_bbox.x_min − 8mm`；
- 没有空白带时：删掉 `.qr`，速查内容并入正文第一栏顶部；
- 关键：`.qr` 的**边框线**也会打印，必须一起限宽（`max-width` 会让 border 跟着收）。

## 第 4 步：构建

```bash
python scripts/build_sheet.py --html work/sheet.html --out out/一页纸.pdf \
    --template work/template.json --pad <pad>mm --fit
```

## 第 5 步：叠印复核

```bash
python scripts/overlay_check.py --pdf out/一页纸.pdf --template 用户模板.pdf \
    --page 1 --safe-y-mm <start> --allow-band 0,3,<x_max>,18 --out out/overlay.png
```

- `safe_zone_ink` 必须为 0；
- 若报出 `ink_bands_above_safe`，看每条的 `x_max_mm`：
  - 超过 `seal_bbox.x_min` → 压章，收窄速查块；
  - `y` 落在表头文字区 → pad 不够。

## 第 6 步：记录参数

把实测值写进 `work/template.json`（脚本已生成骨架），并在回复里告诉用户：

```
模板：<名字>，A4，正文起始 89mm，印章区 x≥148.7,y≤57mm，
pad=81mm，速查块限宽 140mm。
```

下次同一门课/同一模板直接复用这份 JSON。

## 常见模板类型与对策

| 模板类型 | 特征 | 对策 |
|---|---|---|
| 学校开卷预备纸 | 表头 + 身份栏 + 红章 + 注意事项 | 正文从注意事项下方起；速查放标题上方空白带 |
| 纯空白 A4 | 无任何印刷 | `pad=0`，整页三栏，边距 8mm |
| 带页眉页脚 | 顶/底有横线与文字 | `pad` 让开页眉，`margins.bottom` 加大让开页脚 |
| 双栏表格纸 | 有分栏线 | 忽略模板栏线，按自己的三栏排（除非用户要求对齐） |
| 带水印/底色 | 灰底、水印 | 仍按白底黑字排，交付前叠印确认可读 |

## 判定“能不能用这张模板”的三个条件

1. 页面是 A4（或用户明确要求其它尺寸）；
2. 第 1 页有 ≥ 60mm 的连续空白区放正文（不够就只剩第 2 页，内容要减半）；
3. 印章/表头不在正文区中间（在右上或顶部才容易避让）。
