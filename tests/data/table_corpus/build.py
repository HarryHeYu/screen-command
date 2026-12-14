"""构建双项目共用的表格测试语料。

产出 corpus/fixtures/*.json，统一格式：
    {"name", "source": synthetic|real-ocr, "split": train|holdout,
     "kind": table|prose|mixed, "blocks": [...], "tables": [{"header","rows"}], "notes"}

真实样本由「渲染图片 → 仓库自带 RapidOCR 引擎识别 → 按几何关系把 OCR 文本对回
期望单元格」得到，期望值是引擎实际识别出的文字，不是凭空写的。

    python build.py [--skip-real]
"""

import json
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fixtures")
IMG = os.path.join(HERE, "images")
ANALYSIS = HERE
sys.path.insert(0, HERE)

FONT = "C:/Windows/Fonts/msyh.ttc"
F_TITLE = ImageFont.truetype(FONT, 24)
F_CELL = ImageFont.truetype(FONT, 21)
F_TEXT = ImageFont.truetype(FONT, 20)


# ---------------------------------------------------------------- 合成样本

def text_width(text, font=F_CELL):
    try:
        return int(font.getlength(text))
    except Exception:  # noqa: BLE001
        return sum(20 if ord(ch) > 0x2E80 else 10 for ch in text)


def block(x0, y0, x1, y1, text, score=0.95):
    return {
        "box": [[round(x0, 1), round(y0, 1)], [round(x1, 1), round(y0, 1)],
                [round(x1, 1), round(y1, 1)], [round(x0, 1), round(y1, 1)]],
        "score": score,
        "text": text,
    }


ROW_H = 40
PAD = 8
FONT_H = 26


def add_table(blocks, x, y, cols, rows, align=None, blank=(), jitter=0, row_h=ROW_H):
    align = align or ["left"] * len(cols)
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            if not text or (r, c) in blank:
                continue
            w = sum(20 if ord(ch) > 0x2E80 else 10 for ch in text)
            col_x = x + sum(cols[:c])
            if align[c] == "right":
                bx = col_x + cols[c] - PAD - w
            elif align[c] == "center":
                bx = col_x + (cols[c] - w) // 2
            else:
                bx = col_x + PAD
            by = y + r * row_h + PAD
            if jitter:
                bx += random.randint(-jitter, jitter)
                by += random.randint(-jitter, jitter)
            blocks.append(block(bx, by, bx + w, by + FONT_H, text))
    grid = [list(r) for r in rows]
    for r, c in blank:
        grid[r][c] = ""
    return {"header": grid[0], "rows": grid[1:]}


def add_paragraph(blocks, x, y, lines, width=760, line_h=32):
    for i, line in enumerate(lines):
        by = y + i * line_h
        blocks.append(block(x, by, x + width, by + 22, line))


def save(name, kind, blocks, tables, source="synthetic", split="train", notes=""):
    data = {
        "name": name,
        "source": source,
        "split": split,
        "kind": kind,
        "blocks": blocks,
        "tables": tables,
        "notes": notes,
    }
    with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    return name


HEAD4 = ["城市", "销量", "同比", "负责人"]
DATA4 = [
    ["北京", "1280.5", "12.3%", "张三"],
    ["上海", "1093.2", "8.7%", "李四"],
    ["广州", "874.6", "-2.1%", "王五"],
    ["深圳", "1567.9", "21.4%", "赵六"],
]
COLS4 = [110, 170, 100, 120]


def gen_synthetic():
    names = []
    random.seed(1)

    # 不同列数
    for k, cols in ((2, [130, 150]), (3, [110, 150, 110]), (4, COLS4),
                    (5, [90, 120, 110, 100, 120]), (6, [80, 100, 100, 100, 110, 90])):
        blocks = []
        rows = [["列%d" % (i + 1) for i in range(k)]]
        for r in range(3):
            rows.append(["r%dc%d" % (r + 1, i + 1) for i in range(k)])
        t = add_table(blocks, 40, 60, cols, rows)
        names.append(save("syn_cols%d" % k, "table", blocks, [t]))

    # 对齐方式
    for align, tag in (
        (["left"] * 3, "left"),
        (["right"] * 3, "right"),
        (["center"] * 3, "center"),
        (["left", "center", "right"], "mix"),
    ):
        blocks = []
        rows = [["项目", "数量", "金额"]] + [
            ["A-1", "12", "1,200"], ["B-22", "7", "980"], ["C-333", "145", "12,345"],
        ]
        t = add_table(blocks, 40, 60, [140, 110, 150], rows, align)
        names.append(save("syn_align_" + tag, "table", blocks, [t]))

    # 空白单元格 / 缺块
    for tag, blank in (
        ("one", {(2, 1)}),
        ("corner", {(1, 0)}),
        ("row_tail", {(3, 3)}),
        ("scatter", {(1, 2), (2, 0), (4, 1)}),
    ):
        blocks = []
        t = add_table(blocks, 40, 60, COLS4, [HEAD4] + DATA4, blank=blank)
        names.append(save("syn_blank_" + tag, "table", blocks, [t]))

    # 多表
    blocks = []
    t1 = add_table(blocks, 40, 40, [110, 140], [["城市", "销量"], ["北京", "1280"], ["上海", "1093"]])
    add_paragraph(blocks, 40, 180, ["下表是另一组数据。"])
    t2 = add_table(blocks, 40, 240, [110, 140], [["型号", "功率"], ["A-100", "120W"], ["B-200", "250W"]])
    names.append(save("syn_two_same", "table", blocks, [t1, t2]))

    blocks = []
    t1 = add_table(blocks, 40, 40, [100, 130, 100], [["项目", "金额", "占比"],
                                                    ["收入", "1000", "62%"], ["成本", "400", "25%"]])
    add_paragraph(blocks, 40, 190, ["第二张表列数不同。"])
    t2 = add_table(blocks, 40, 250, [120, 160], [["设备", "数量"], ["打印机", "3"], ["扫描仪", "2"]])
    names.append(save("syn_two_diff", "table", blocks, [t1, t2]))

    blocks = []
    t1 = add_table(blocks, 40, 40, [110, 140], [["城市", "销量"], ["北京", "1280"]])
    t2 = add_table(blocks, 40, 210, [110, 140], [["型号", "功率"], ["A-100", "120W"]])
    names.append(save("syn_adjacent", "table", blocks, [t1, t2]))

    # 标题 / 页脚
    blocks = [block(40, 20, 40 + 260, 46, "表 1 各城市销量")]
    t = add_table(blocks, 40, 70, COLS4, [HEAD4] + DATA4)
    names.append(save("syn_caption", "table", blocks, [t]))

    blocks = []
    t = add_table(blocks, 40, 60, COLS4, [HEAD4] + DATA4[:3])
    fy = 60 + 4 * 40 + 20
    blocks.append(block(40, fy, 140, fy + 20, "第 3 页"))
    blocks.append(block(300, fy, 400, fy + 20, "内部资料"))
    blocks.append(block(520, fy, 620, fy + 20, "2024-05"))
    names.append(save("syn_footer", "table", blocks, [t]))

    # 正文
    lines = [
        "随着深度学习技术的快速发展，文本识别在移动端",
        "的应用越来越广泛。与服务器端相比，移动端设备",
        "的算力与内存都受到严格限制，因此轻量化的模型",
        "设计变得尤为重要。本文提出了一种新的通道剪枝",
    ]
    blocks = []
    for i, line in enumerate(lines):
        blocks.append(block(40, 40 + i * 34, 420, 66 + i * 34, line))
        blocks.append(block(580, 40 + i * 34, 960, 66 + i * 34, line[::-1]))
    names.append(save("syn_prose2", "prose", blocks, []))

    blocks = []
    add_paragraph(blocks, 40, 40, [
        "这一节讨论实验设置与评测指标，所有模型均在同样的硬件上运行。",
        "训练数据来自三个公开数据集，验证集与测试集互不重叠。",
        "为了避免随机性带来的影响，每组配置重复三次并取平均值。",
    ])
    names.append(save("syn_prose1", "prose", blocks, []))

    # 短句双栏（容易被误判成表格）
    blocks = []
    short = ["春天来了", "柳树发芽", "燕子归来", "河水解冻", "孩子放风筝", "老人晒太阳"]
    for i, line in enumerate(short):
        blocks.append(block(40, 40 + i * 34, 300, 62 + i * 34, line))
        blocks.append(block(480, 40 + i * 34, 760, 62 + i * 34, line[::-1]))
    names.append(save("syn_short_prose2", "prose", blocks, []))

    # 键值对（两列，值长短不一）
    blocks = [block(40, 40, 220, 62, "名称"), block(300, 40, 420, 62, "取值")]
    kv = [("超时时间", "30s"), ("最大重试次数", "3"), ("并发数", "8"), ("缓存大小", "1GB")]
    for i, (k, v) in enumerate(kv):
        blocks.append(block(40, 76 + i * 36, 220, 98 + i * 36, k))
        blocks.append(block(300, 76 + i * 36, 420, 98 + i * 36, v))
    names.append(save("syn_kv", "table", blocks, [{"header": ["名称", "取值"], "rows": [[k, v] for k, v in kv]}]))

    # 抖动 / 乱序
    blocks = []
    t = add_table(blocks, 40, 60, COLS4, [HEAD4] + DATA4, jitter=3)
    names.append(save("syn_jitter", "table", blocks, [t]))
    random.shuffle(blocks)
    names.append(save("syn_shuffled", "table", blocks, [t]))

    # 重复检测（同一格两个几乎重合的块）
    blocks = []
    t = add_table(blocks, 40, 60, [120, 140], [["名称", "数量"], ["苹果", "3"], ["香蕉", "12"]])
    blocks.append(block(41, 62, 81, 88, "名称"))  # 与表头第一格重复
    names.append(save("syn_duplicate", "table", blocks, [t]))

    # 单行表格（只有表头、没有数据行：不算表格，应退化为正文）
    blocks = []
    add_table(blocks, 40, 60, [120, 140], [["名称", "数量"]])
    names.append(save("syn_single_row", "prose", blocks, []))

    # 宽首列 / 长文本
    blocks = []
    rows = [["说明", "数值"]] + [["第%d项统计口径说明" % i, str(100 + i)] for i in range(1, 4)]
    t = add_table(blocks, 40, 60, [300, 120], rows)
    names.append(save("syn_wide_first", "table", blocks, [t]))

    # 混排
    blocks = []
    add_paragraph(blocks, 40, 30, ["本节给出评测结果。", "所有实验在相同环境完成。"])
    t = add_table(blocks, 40, 130, COLS4, [HEAD4] + DATA4)
    add_paragraph(blocks, 40, 330, ["由上表可见表现稳定。", "后续会补充对比实验。"])
    names.append(save("syn_mixed", "mixed", blocks, [t]))

    # 退化输入
    names.append(save("syn_empty", "prose", [], []))
    names.append(save("syn_one_block", "prose", [block(0, 0, 50, 20, "唯一")], []))

    return names


# ---------------------------------------------------------------- 真实 OCR 样本

def render(spec, path):
    """按 spec 画一张表格图，返回每个单元格的位置。"""
    cols = spec["cols"]
    rows = spec["rows"]
    row_h = spec.get("row_h", 44)
    pad = 14
    width = sum(cols) + pad * 2
    top = 20
    title = spec.get("title")
    head = spec.get("page_header")
    foot = spec.get("page_footer")
    body_h = row_h * len(rows)
    height = top + (46 if title else 0) + (36 if head else 0) + body_h + (36 if foot else 0) + 40
    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    y = top
    if title:
        d.text((pad, y), title, font=F_TITLE, fill="black")
        y += 46
    if head:
        d.text((pad, y), head, font=F_TEXT, fill="black")
        y += 36
    x0, y0 = pad, y
    align = spec.get("align") or ["left"] * len(cols)
    cells = []
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            if not text or (r, c) in spec.get("blank", set()):
                continue
            cx = x0 + sum(cols[:c])
            tw = text_width(text)
            if align[c] == "right":
                tx = cx + cols[c] - 12 - tw
            elif align[c] == "center":
                tx = cx + (cols[c] - tw) // 2
            else:
                tx = cx + 12
            ty = y0 + r * row_h + 10
            d.text((tx, ty), text, font=F_CELL, fill="black")
            cells.append({"row": r, "col": c, "x0": cx, "y0": y0 + r * row_h,
                          "x1": cx + cols[c], "y1": y0 + (r + 1) * row_h, "text": text})
    if spec.get("bordered"):
        for r in range(len(rows) + 1):
            yy = y0 + r * row_h
            d.line([(x0, yy), (x0 + sum(cols), yy)], fill="black", width=2)
        xs = [x0]
        for cw in cols:
            xs.append(xs[-1] + cw)
        for x in xs:
            d.line([(x, y0), (x, y0 + body_h)], fill="black", width=2)
    if foot:
        d.text((pad, y0 + body_h + 12), foot, font=F_TEXT, fill="black")
    img.save(path)
    return cells, (x0, y0, x0 + sum(cols), y0 + body_h)


def map_to_grid(blocks, cells, nrow, ncol):
    """按几何位置把 OCR 文本对回期望单元格。"""
    grid = [["" for _ in range(ncol)] for _ in range(nrow)]
    used = set()
    for cell in cells:
        cx = (cell["x0"] + cell["x1"]) / 2
        cy = (cell["y0"] + cell["y1"]) / 2
        best, best_d = None, None
        for i, b in enumerate(blocks):
            if i in used:
                continue
            xs = [p[0] for p in b["box"]]
            ys = [p[1] for p in b["box"]]
            bx = (min(xs) + max(xs)) / 2
            by = (min(ys) + max(ys)) / 2
            if not (cell["x0"] - 6 <= bx <= cell["x1"] + 6):
                continue
            if not (cell["y0"] - 6 <= by <= cell["y1"] + 6):
                continue
            dist = abs(bx - cx) + abs(by - cy)
            if best is None or dist < best_d:
                best, best_d = i, dist
        if best is not None:
            used.add(best)
            grid[cell["row"]][cell["col"]] = blocks[best]["text"]
    return grid


def gen_real(limit=None):
    from run_engine import run  # analysis/run_engine.py

    specs = []
    base_rows = [["City", "Sales", "Share", "Owner"],
                 ["Beijing", "1280", "12%", "Zhang"],
                 ["Shanghai", "1093", "8%", "Li"],
                 ["Guangzhou", "874", "2%", "Wang"],
                 ["Shenzhen", "1568", "21%", "Zhao"]]
    specs.append(("real_plain4", {"cols": [120, 150, 100, 130], "rows": base_rows}))
    specs.append(("real_bordered4", {"cols": [120, 150, 100, 130], "rows": base_rows, "bordered": True}))
    specs.append(("real_right4", {"cols": [120, 150, 100, 130], "rows": base_rows,
                                  "align": ["left", "right", "right", "left"]}))
    specs.append(("real_center4", {"cols": [120, 150, 100, 130], "rows": base_rows,
                                   "align": ["center"] * 4}))
    specs.append(("real_3col", {"cols": [140, 150, 120], "rows": [
        ["Item", "Qty", "Price"], ["Apple", "3", "1.20"], ["Banana", "12", "0.50"], ["Cherry", "8", "2.00"]],
        "bordered": True}))
    specs.append(("real_2col", {"cols": [200, 160], "rows": [
        ["Device", "Count"], ["Printer", "3"], ["Scanner", "2"], ["Projector", "1"]],
        "bordered": True}))
    specs.append(("real_5col", {"cols": [100, 110, 120, 110, 120], "rows": [
        ["No", "Name", "Qty", "Price", "Total"],
        ["1", "Pen", "12", "2", "24"],
        ["2", "Book", "3", "15", "45"],
        ["3", "Bag", "1", "99", "99"]], "bordered": True}))
    specs.append(("real_blank", {"cols": [110, 140, 130, 120], "rows": [
        ["Name", "Dept", "No", "Note"], ["Zhang", "RD", "A-1024", ""],
        ["Li", "", "B-2048", "Temp"], ["Wang", "Mkt", "", ""], ["Zhao", "Ops", "D-4096", ""]],
        "bordered": True}))
    specs.append(("real_caption", {"cols": [120, 150, 100, 130], "rows": base_rows,
                                   "title": "Table 1 City Sales"}))
    specs.append(("real_header_footer", {"cols": [120, 150, 100, 130], "rows": base_rows,
                                         "page_header": "Annual Report 2024",
                                         "page_footer": "Page 3 of 12"}))
    specs.append(("real_dense", {"cols": [90, 140, 110], "rows": [["No", "Item", "Qty"]] +
                                 [["%d" % i, "Item %d" % i, "%d" % (i * 3)] for i in range(1, 9)],
                                 "bordered": True}))
    specs.append(("real_wide_first", {"cols": [280, 120], "rows": [
        ["Description", "Value"], ["First measurement note", "120"],
        ["Second measurement note", "35"], ["Third measurement note", "980"]]}))
    specs.append(("real_mixed_page", {"cols": [120, 150, 100, 130], "rows": base_rows,
                                      "title": "Results"}))
    specs.append(("real_two_tables", {"cols": [120, 150, 100], "rows": [
        ["Item", "Qty", "Price"], ["Apple", "3", "1.20"], ["Banana", "12", "0.50"]],
        "bordered": True}))
    specs.append(("real_grid_tight", {"cols": [80, 90, 90, 90], "rows": [
        ["A", "B", "C", "D"], ["1", "2", "3", "4"], ["5", "6", "7", "8"]], "bordered": True}))

    names = []
    os.makedirs(IMG, exist_ok=True)
    for name, spec in specs[:limit] if limit else specs:
        path = os.path.join(IMG, name + ".png")
        cells, table_box = render(spec, path)
        res = run(path)
        if res["code"] != 100:
            print("跳过 %s：引擎返回 %s" % (name, res["code"]))
            continue
        blocks = [{"box": b["box"], "score": b.get("score", 0.9), "text": b["text"]}
                  for b in res["data"]]
        nrow = len(spec["rows"])
        ncol = len(spec["cols"])
        grid = map_to_grid(blocks, cells, nrow, ncol)
        # 只保留落在表格区域内、或作为标题/页眉页脚的块
        tables = [{"header": grid[0], "rows": grid[1:]}]
        names.append(save(name, "table", blocks, tables, source="real-ocr", split="holdout",
                          notes="PIL 渲染 + RapidOCR 识别，期望值按几何对回"))
    return names


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    syn = gen_synthetic()
    print("合成样本 %d" % len(syn))
    if "--skip-real" not in sys.argv:
        real = gen_real()
        print("真实 OCR 样本 %d" % len(real))
    print("总计", len(os.listdir(OUT)))
