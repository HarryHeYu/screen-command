# 表格语料（102 份，冻结）

这里放的是 Screen Command 表格重建的回归语料，同时也用来和 Umi-OCR 的 tbpu
表格方案做一致性对照。数据本身是 JSON，每份一个样本：

```json
{
 "name": "...",
 "source": "synthetic" | "real-ocr",
 "split": "train" | "holdout",
 "kind": "table" | "mixed" | "prose" | "ambiguous",
 "blocks": [{"box": [[x0,y0],[x1,y0],[x1,y1],[x0,y1]], "score": 0.95, "text": "..."}],
 "tables": [{"header": ["..."], "rows": [["..."]]}]
}
```

`blocks` 就是几何输入（像素坐标 + 文本），`tables` 是期望的表格结构；
`kind=prose` 表示这份输入不该被识别成表格，`kind=mixed` 表示页面上既有正文
也有表格。

## 来源与许可

- **synthetic（72 份）**：脚本按固定随机种子生成的矩形版面，没有图片，
  纯坐标和文本，随本仓库一并分发。
- **real-ocr（30 份）**：本机用 Pillow 渲染表格图片，再用 Umi-OCR 发布包自带的
  `RapidOCR-json` 引擎识别，然后把 OCR 文本按几何位置对回期望单元格——所以
  期望值就是引擎实际识别出的字，不是人工誊写的。**这批不是自然采集的文档**，
  是「渲染图 + 真实引擎输出」，请不要当成真实扫描件的统计。
- 图片和引擎都不随仓库分发（体积大、且引擎另有许可）。复现方法见下。

## 指标定义

- 表格数量正确率：检出的表格数 == 期望表格数。
- 行列结构完全匹配率：逐格文本（去首尾空白）与期望完全一致。
- 单元格位置正确率：逐格对比的命中数 / 分母（期望与检出的格数取大者，
  多检出的格子也计入分母）。
- 非表格误判率：`kind=prose` 的样本里被识别出表格的比例。
- 原始文本保留率：输入块文本仍然出现在输出里的比例。
- `ambiguous` 的两份（短句双栏、键值对）几何上与两列表格无法区分，
  单独统计，不计入误判率。

## 怎么跑

```bash
# 只跑表格核心（不依赖 Qt / OCR）
python tests/data/table_corpus/bench.py

# 和 Umi-OCR 的核心做一致性对照（需要一份 Umi-OCR 源码）
python tests/data/table_corpus/cross_check.py --umi <UmiOCR-data/py_src>
```

`tests/test_table_corpus.py` 会用同一批数据跑回归阈值。

## 怎么重新生成

1. 合成样本：`python build.py --skip-real && python build_synth2.py && python build_extra.py`
   （`build_extra.py` 最后会重写 `manifest.json`）。
2. 真实 OCR 样本：先准备 Umi-OCR 发布包，把 `UMI_OCR_ENGINE` 指向
   `.../UmiOCR-data/plugins/win7_x64_RapidOCR-json`，然后
   `python build.py && python build_more.py`。
   这一步会重新渲染图片、重新识别，**结果可能随引擎版本变化**，所以仓库里
   存的是当时冻结的那一份。
3. 冻结指纹见 `manifest.json` 的 `sha256`（对所有样本 JSON 排序后计算）。
