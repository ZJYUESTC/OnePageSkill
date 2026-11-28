# 模板：默认电子科大 + 自定义模板

## 1. 内置模板资产

默认模板的扫描件与实测参数都在技能包里，**不需要用户再上传**：

| 文件 | 用途 |
|---|---|
| `assets/templates/uestc-openbook-prep.jpg` | 模板扫描件（A4，含标题/身份栏/红章/注意事项） |
| `assets/templates/uestc-openbook-prep.spec.json` | 实测参数（表头末端、印章框、建议起始位置、pad） |
| `assets/default_template.json` | 构建脚本直接读取的模板参数 |

实测结果（150dpi 自动测量）：

```
页面：210 × 297 mm
表头墨迹末端：85.0 mm
建议正文起始：88.0 mm（+3mm 余量）
实际采用：89.0 mm，pad = 81mm
红色印章框：x 148.7–192.4 mm，y 14.4–57.0 mm
```

### 默认模板的“三块禁区”

| 区域 | 范围 | 说明 |
|---|---|---|
| 标题 + 身份栏 | y ≈ 20–55mm | 不能压 |
| 右上红章 | x ≥ 148.7mm，y ≤ 57mm | 速查块右端必须 <140mm |
| 注意事项 | y ≈ 62–85mm | 正文从其下方开始（89mm） |

第 2 页整页可用，只留 6mm 边距。

### pad 的算法

```
pad = content_start_mm_page1 − margins_mm.top = 89 − 8 = 81mm
```

HTML 里放 `<div class="pad"></div>`，CSS `.pad{height:var(--pad)}`；构建脚本用 `--pad 81mm` 覆盖。

> 自动测量值是 88mm；实际取 89mm，多留 1mm 给纸张/打印偏移。

## 2. 用户上传新模板

用户给了别的模板（扫描图或空白 PDF）时，**以用户模板为准**。按 `references/template-onboarding.md` 的 5 步走：

1. 确认页面尺寸（A4？）；
2. `measure_template.py` 测表头末端与印章框；
3. 算 `pad`（宁可多 1–2mm）；
4. 限速查块宽度（x 上限 = 印章 x_min − 8mm，边框线一起限）；
5. 构建后 `overlay_check.py` 叠印复核。

```bash
python scripts/measure_template.py --template 用户模板.pdf --out work/template.json
python scripts/build_sheet.py --html work/sheet.html --out out/一页纸.pdf \
    --template work/template.json --pad <pad>mm --fit
python scripts/overlay_check.py --pdf out/一页纸.pdf --template 用户模板.pdf \
    --page 1 --safe-y-mm <start> --allow-band 0,3,<x_max>,18 --out out/overlay.png
```

## 3. 页边距与打印安全

- 侧边 6.5mm、顶 8mm、底 6mm：多数激光/喷墨打印机可完整打印；
- 打印机下边距吃纸多时，底部内容再上移 2mm，或打印选 97%；
- 不要把边距压到 3mm 以下（硬件边距 4–5mm 会裁掉）。

## 4. 双面与翻页

- 双面打印选“短边翻页”，第 2 页方向才与第 1 页一致；
- 只有“长边翻页”时，第 2 页会倒置——在 HTML 里给第 2 页容器加 `transform: rotate(180deg)`；
- 左侧留 2mm 装订余量。

## 5. 模板检查清单

- [ ] 页面确实 A4（或已改 `@page size`）；
- [ ] 表头/印章区域实测，`--pad` 足够；
- [ ] 第 2 页是否真空白（有的模板背面有页脚）；
- [ ] 模板有底色/水印时，交付前叠印确认可读；
- [ ] 速查块的**边框线**也在禁区之外（不只是文字）。
