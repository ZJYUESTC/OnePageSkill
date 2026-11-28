# 常见问题与处理

## 1. 找不到 Edge / Chrome

`build_sheet.py` 会按顺序找：

```
C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe
C:\Program Files\Microsoft\Edge\Application\msedge.exe
/usr/bin/microsoft-edge
/usr/bin/google-chrome
/usr/bin/chromium
```

都不在时用 `--edge "路径"` 指定。Windows 上 Edge 一般随系统安装；Linux 需 `microsoft-edge` 或 Chrome。

## 2. 输出路径含中文导致失败

旧版 Chromium 的 `--print-to-pdf` 对非 ASCII 路径可能失败。脚本会把中间文件写到临时 ASCII 目录，最后再复制到目标名；如果仍失败，手动 `--out work/sheet_tmp.pdf` 再改名。

## 3. PDF 被占用，无法覆盖

阅读器（或预览面板）打开着旧 PDF 时，覆盖会报 `PermissionError`。处理：**换新文件名**（`-v2`、`-v3`），或先关闭阅读器。脚本默认捕获该错误并给出提示。

## 4. 每次渲染结果不稳定 / 上次的 PDF 没更新

Chromium 复用 `--user-data-dir` 时可能不重写文件。脚本每次用**独立临时 profile**，并渲染后校验文件 mtime/size。若你手动调 Edge，记得换 profile。

## 5. 字体子集化后文件仍很大

PDF 里嵌入了完整中文字体（几 MB 到十几 MB）。处理：

```python
doc.subset_fonts()
doc.save(out, deflate=True, garbage=4, clean=True)
```

有时 subset 后书签会丢，保存后重新 `set_toc`。

## 6. 中文被排成斜体、出现“删除线”错觉

CSS 里 `.m{font-style:italic}` 会让中文字体合成斜体，某些字（如“晴/阴”）看起来像被划了一道。处理：**不要把含中文的 span 设成 italic**；变量公式用 `font-style:normal` + 衬线字体，或只对拉丁字母用斜体。

## 7. 页数总是 3 页 / 差一两行

- 先用 `--fit` 让脚本找字号，不要手调；
- 若最小字号（7.5）仍 3 页：删内容（先删“了解”级、重复例题），或缩小行距 0.02–0.04；
- 若 2 页但第 2 页很空：加内容或放大字号（`--fs-max` 调高）。

## 8. 第 1 页有大块空白、第 2 页挤

说明 `--pad` 太大或内容分布不对。调小 `--pad`（模板允许的话），或把第 1 页末尾的节整体移到第 2 页开头（用 `break-before:page`）。

## 9. 栏底参差不齐、出现大洞

- 原因：`break-inside:avoid` 的节太大，塞不进当前栏；
- 处理：把该节拆成两个小节，或允许该节 `break-inside:auto`，或微调字号让节刚好放下。

## 10. 标题孤立在栏底

给 `h2` 加 `break-after: avoid`；仍不行就把标题和第一行包进同一个 `div.sec`。

## 11. 打印后底部被裁

底部内容离纸边 < 5mm。把 `--pad` 调小、底部边距调大（如 8mm），或打印时选 97%。

## 12. 双面打印背面倒置

打印机按“长边翻页”翻纸。改成“短边翻页”；或把第 2 页内容旋转 180°。

## 13. 叠印校验显示压到模板

- 说明 `--pad` 不够：按 `measure_template.py` 的 `suggested_content_start_mm` 重算 `pad = start − margin_top`；
- 若压到印章：给顶部速查块加 `max-width`，或把速查块移到正文第一栏顶部。

## 14. 内容太多，实在压不下

一页纸的物理上限约 8000–9000 汉字当量。压不下时按此顺序砍：

1. 纯文字解释、背景介绍；
2. 重复例题（保留 1 个代表）；
3. 低频知识点（“了解”级）；
4. 证明细节（只留关键两步）；
5. 图（只留“必须画”的）。

砍完仍不够：和用户确认是否允许缩到 6.5pt（不推荐）或改成 3 页（违背“一页纸”，需用户同意）。
