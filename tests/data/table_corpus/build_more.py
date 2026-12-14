"""在 build.py 的基础上再补真实 OCR 样本（双表页、正文页、更多表格版式）。"""

import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

import build
from build import F_CELL, F_TEXT, F_TITLE, IMG, map_to_grid, render, save, text_width

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_engine import run  # noqa: E402


def compose_two(spec_a, spec_b, path, gap=70, mid_text=None, bordered=(True, True)):
    """把两张表上下拼到同一张图上。"""
    pa = os.path.join(IMG, "_tmp_a.png")
    pb = os.path.join(IMG, "_tmp_b.png")
    cells_a, _ = render(dict(spec_a, bordered=bordered[0]), pa)
    cells_b, _ = render(dict(spec_b, bordered=bordered[1]), pb)
    img_a = Image.open(pa)
    img_b = Image.open(pb)
    pad = 20
    width = max(img_a.width, img_b.width) + pad * 2
    mid_h = 36 if mid_text else 0
    height = img_a.height + img_b.height + gap + mid_h + pad * 2
    canvas = Image.new("RGB", (width, height), "white")
    canvas.paste(img_a, (pad, pad))
    d = ImageDraw.Draw(canvas)
    if mid_text:
        d.text((pad + 14, pad + img_a.height + 8), mid_text, font=F_TEXT, fill="black")
    yb = pad + img_a.height + gap + mid_h
    canvas.paste(img_b, (pad, yb))
    canvas.save(path)
    cells = []
    for c in cells_a:
        cells.append(dict(c, x0=c["x0"] + pad, x1=c["x1"] + pad,
                          y0=c["y0"] + pad, y1=c["y1"] + pad))
    cells_a = cells
    cells = []
    for c in cells_b:
        cells.append(dict(c, x0=c["x0"] + pad, x1=c["x1"] + pad,
                          y0=c["y0"] + yb, y1=c["y1"] + yb))
    cells_b = cells
    os.remove(pa)
    os.remove(pb)
    return cells_a, cells_b


def render_prose(path, lines_per_col, width=420, gap=120):
    font = F_TEXT
    col_h = len(lines_per_col[0]) * 34
    W = (width + gap) * len(lines_per_col) + 80
    H = col_h + 80
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    for ci, lines in enumerate(lines_per_col):
        for li, line in enumerate(lines):
            d.text((40 + ci * (width + gap), 40 + li * 34), line, font=font, fill="black")
    img.save(path)


LINES = [
    "随着深度学习技术的快速发展，文本识别在移动端",
    "的应用越来越广泛。与服务器端相比，移动端设备",
    "的算力与内存都受到严格限制，因此轻量化的模型",
    "设计变得尤为重要。本文提出了一种新的通道剪枝",
    "方法，在保持精度的同时将模型体积压缩了百分之",
]


def add_real(name, path, cells, kind="table", nrow=0, ncol=0, note=""):
    res = run(path)
    if res["code"] != 100:
        print("跳过 %s：引擎 %s" % (name, res["code"]))
        return None
    blocks = [{"box": b["box"], "score": b.get("score", 0.9), "text": b["text"]}
              for b in res["data"]]
    if kind == "table":
        grid = map_to_grid(blocks, cells, nrow, ncol)
        tables = [{"header": grid[0], "rows": grid[1:]}]
    else:
        tables = []
    return save(name, kind, blocks, tables, source="real-ocr", split="holdout", notes=note)


def add_real_multi(name, path, groups, kind="table", note=""):
    """一张图里有多张表：groups = [(cells, nrow, ncol), ...]。"""
    res = run(path)
    if res["code"] != 100:
        print("跳过 %s：引擎 %s" % (name, res["code"]))
        return None
    blocks = [{"box": b["box"], "score": b.get("score", 0.9), "text": b["text"]}
              for b in res["data"]]
    tables = []
    for cells, nrow, ncol in groups:
        grid = map_to_grid(blocks, cells, nrow, ncol)
        tables.append({"header": grid[0], "rows": grid[1:]})
    return save(name, kind, blocks, tables, source="real-ocr", split="holdout", notes=note)


def main():
    names = []
    rows_a = [["Item", "Qty", "Price"], ["Apple", "3", "1.20"], ["Banana", "12", "0.50"]]
    rows_b = [["Device", "Count"], ["Printer", "3"], ["Scanner", "2"]]

    # 双表页（有间隔，列数不同）
    ca, cb = compose_two({"cols": [120, 100, 110], "rows": rows_a},
                         {"cols": [140, 110], "rows": rows_b},
                         os.path.join(IMG, "real_two_gap.png"), gap=90)
    names.append(add_real_multi("real_two_gap", os.path.join(IMG, "real_two_gap.png"),
                                [(ca, 3, 3), (cb, 3, 2)], note="两张表上下排列，列数不同"))
    # 双表页（中间一行字，列数相同）
    ca, cb = compose_two({"cols": [120, 100, 110], "rows": rows_a},
                         {"cols": [120, 100, 110], "rows": [["No", "Name", "Total"],
                                                            ["1", "Pen", "24"], ["2", "Book", "45"]]},
                         os.path.join(IMG, "real_two_text.png"), gap=80,
                         mid_text="The table below lists stationery.")
    names.append(add_real_multi("real_two_text", os.path.join(IMG, "real_two_text.png"),
                                [(ca, 3, 3), (cb, 3, 3)], note="两张同列数表，中间夹一行正文"))

    # 正文页
    for name, cols in (("real_prose2", 2), ("real_prose3", 3)):
        p = os.path.join(IMG, name + ".png")
        render_prose(p, [LINES, [s[::-1] for s in LINES], LINES][:cols])
        names.append(add_real(name, p, [], kind="prose", note="%d 栏正文" % cols))

    # 更多表格版式
    specs = [
        ("real_6col", {"cols": [80, 100, 100, 100, 110, 90],
                       "rows": [["A", "B", "C", "D", "E", "F"],
                                ["1", "2", "3", "4", "5", "6"],
                                ["7", "8", "9", "10", "11", "12"]], "bordered": True}),
        ("real_cjk", {"cols": [110, 140, 120],
                      "rows": [["城市", "人口", "面积"], ["北京", "2189", "16410"],
                               ["上海", "2487", "6340"], ["广州", "1868", "7434"]]}),
        ("real_money", {"cols": [150, 150, 100],
                        "rows": [["项目", "金额", "占比"], ["收入", "1,280,000", "62%"],
                                 ["成本", "870,000", "42%"]], "bordered": True}),
        ("real_mixed_lang", {"cols": [130, 170, 110],
                             "rows": [["型号 Model", "参数 Spec", "数量 Qty"],
                                      ["A-100", "220V 50Hz", "12"],
                                      ["B-200", "380V 50Hz", "7"]]}),
        ("real_tiny", {"cols": [70, 90, 90], "rows": [["A", "B", "C"], ["1", "2", "3"]],
                       "row_h": 36}),
        ("real_big_font", {"cols": [160, 180, 140],
                           "rows": [["Name", "Value", "Unit"], ["Width", "120", "mm"],
                                    ["Height", "80", "mm"]], "row_h": 56}),
        ("real_empty_mid", {"cols": [120, 140, 120],
                            "rows": [["Name", "Qty", "Note"], ["Pen", "", "red"],
                                     ["", "12", "blue"], ["Bag", "3", ""]], "bordered": True}),
        ("real_long_text", {"cols": [120, 360],
                            "rows": [["Item", "Description"],
                                     ["A", "A long description that fills the cell"],
                                     ["B", "Another long description here"]]}),
    ]
    for name, spec in specs:
        p = os.path.join(IMG, name + ".png")
        cells, _ = render(spec, p)
        names.append(add_real(name, p, cells,
                              nrow=len(spec["rows"]), ncol=len(spec["cols"]),
                              note="版式变体"))

    # 单栏正文、稀疏表格、较多行
    p = os.path.join(IMG, "real_prose1.png")
    render_prose(p, [LINES * 2])
    names.append(add_real("real_prose1", p, [], kind="prose", note="单栏正文"))

    p = os.path.join(IMG, "real_sparse.png")
    cells, _ = render({"cols": [130, 150, 120],
                       "rows": [["Item", "Qty", "Unit"], ["Pen", "12", "pcs"],
                                ["Book", "3", "pcs"], ["Bag", "1", "pcs"]],
                       "row_h": 72, "bordered": True}, p)
    names.append(add_real("real_sparse", p, cells, nrow=4, ncol=3, note="行距较大的表格"))

    p = os.path.join(IMG, "real_tall.png")
    rows = [["No", "Name", "Qty"]] + [["%d" % i, "Item %d" % i, "%d" % (i * 2)]
                                      for i in range(1, 11)]
    cells, _ = render({"cols": [80, 150, 100], "rows": rows}, p)
    names.append(add_real("real_tall", p, cells, nrow=11, ncol=3, note="11 行表格"))

    names = [n for n in names if n]
    print("追加真实样本 %d" % len(names))
    return names


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    main()
