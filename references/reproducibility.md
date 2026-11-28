# 可复现性：能保证“几乎一样”

严格来说，同一份 HTML **不可能逐字节复现**同一份 PDF：浏览器版本、字体回退、渲染器浮点误差都会让字节不同。但我们可以保证**读者看不出差别**。

## 1. 会变的东西

| 变化源 | 影响 | 可控性 |
|---|---|---|
| 浏览器/Chromium 版本 | 分页点、行距微差 | 固定版本可完全控制 |
| 字体缺失/回退 | 字宽变化 → 换行位置变 | 固定字体、嵌入子集 |
| 浮点舍入 | 列高差 0.1–0.5pt | 不可控，可容忍 |
| 文本抽取差异 | 比较工具的字数统计 | 归一化后比较 |
| 手改 HTML | 内容变化 | 版本控制 |

## 2. 怎么做到“几乎一样”

1. **固定参数，不用 `--fit` 出终稿**  
   `--fit` 每次都会重新搜索字号；终稿应当用 `build.json` 里记录的 `fs / pad / cols` 重跑：
   ```bash
   python scripts/build_sheet.py --html sheet.html --out final.pdf \
       --fs 7.85 --pad 81mm --cols 3
   ```
2. **同一浏览器**：记录版本（`msedge --version`），换机器时优先用同版本；
3. **同一字体**：只用系统自带中文字体（YaHei / PingFang / Noto），不依赖网络字体；
4. **同一 HTML**：`sheet.html` 进版本控制，改内容必须留痕；
5. **不要依赖“自动栏数”出终稿**：`--cols auto` 只在初稿用，定稿写死栏数。

## 3. 验收标准（“几乎一样”）

两份 PDF 对比，满足以下全部即视为通过：

| 指标 | 容差 | 说明 |
|---|---|---|
| 页数 | 必须相同 | 2 页就是 2 页 |
| 文字相似度 | ≥ 0.995 | 归一化后逐字比较 |
| 每页底部位置 | 差 ≤ 3pt（≈1mm） | 版面整体没移动 |
| 墨迹平均差 | ≤ 1% | 栅格化后逐像素比较 |
| 肉眼 | 看不出行位置变化 | 最终以人眼为准 |

工具：

```bash
python scripts/compare_pdfs.py --a golden.pdf --b rebuild.pdf --out diff.json
```

输出 `PASS / WARN / FAIL` 与四项指标。`WARN` 表示“可接受但请看一眼”，`FAIL` 必须查原因。

## 4. 建立基准（golden）

第一次定稿后，把 PDF 和参数一起存档：

```
out/final.pdf              # 基准
out/final.pdf.build.json   # fs / pad / cols / pages
```

以后每次改内容，都用同一组参数重建，再跑 `compare_pdfs.py`。

## 5. 已知不可避免的差异

- 不同操作系统（Windows/macOS）字体度量不同 → 换行点会变，属于**不可复现**，需要重排；
- 浏览器大版本升级（如 Chromium 120 → 130）可能改变分栏与分页算法 → 需要重跑 `--fit` 并更新基准；
- 打印驱动的缩放（“适应页面”）不改变 PDF，只影响纸张输出。

## 6. 记录模板

在 `out/build.json` 之外，建议在回复里附一行：

```
重建：python scripts/build_sheet.py --html sheet.html --out final.pdf \
      --fs 7.85 --pad 81mm --cols 3
校验：compare_pdfs.py 通过（相似度 0.999，底部差 0.4pt，墨迹差 0.3%）
```
