"""表格结构重建核心（纯几何）。

输入是「块」：一块文字 + 它的像素包围盒；输出是若干张表（表头 + 数据行 +
每格的包围盒）。不依赖 OCR 引擎、Qt 或任何第三方库。

这套算法与 Umi-OCR 的 ``ocr/tbpu/parser_tools/table_parse.py`` 同源，思路是：

1. 按纵坐标把块聚成行；
2. 行内按水平间距把相邻块并成单元格；
3. 自上而下扫，把能落到同一组列锚点上的连续行归成一个「局部表格区域」
   （行距突变、格子落不进现有列，就地断开另起一张表）；
4. 每个区域摊平成二维表：并入单元格内的续行，回验首行像不像表头，
   再判断它是不是多栏正文。

两边的差异只在适配层：

- Umi-OCR 的输入是「文本行」级块，这里同样是块级；词级包围盒由
  :mod:`screen_command.table.geometry` 先并成块。
- 这里额外保留每个单元格的包围盒（Umi-OCR 不需要）。
- 单元格并字用的分隔符在本地实现（Umi-OCR 复用其 paragraph_parse）。

改缺陷时优先两边一起改；只在一边成立的改动要写清原因。
"""

from __future__ import annotations

from bisect import insort
from statistics import median

# 行聚类阈值：两块纵向重叠长度占较矮者高度的比例达到该值，视为同一行
ROW_OVERLAP_RATIO = 0.5
# 单元格合并阈值：行内相邻块的水平间距小于 行高 × 该比例 时，视为同一单元格
CELL_MERGE_RATIO = 0.2
# 两个文本块的重叠面积占较小者比例超过该值，视为同一格的重复检测
DUPLICATE_OVERLAP = 0.5
# 表格成立所需的最小行列数
MIN_ROWS = 2
MIN_COLS = 2
# 单元格落到某一列的容差：重叠比例 0.35，或中心距离不超过 列宽 × 0.45 / 行高 × 1.5
COL_OVERLAP_RATIO = 0.35
COL_CENTER_RATIO = 0.45
COL_HEIGHT_RATIO = 1.5
# 首行当表头时，每个格子与本列的重叠比例下限；宽度和列差不多、只是位置偏一点的
# 格子仍算合格，宽度远大于本列的（多半是表格前面横跨几列的一行字）就不算
HEADER_OVERLAP = 0.3
HEADER_WIDTH_RATIO = 1.8
# 垂直方向断开：行距超过 中位行距 × 1.5 且超过 行高 × 1.2，就另起一张表
GAP_SPLIT_RATIO = 1.5
GAP_SPLIT_HEIGHT = 1.2
# 区域里只有一行时估不出行距，放宽到 行高 × 3
# 续行：与上一行间距小于 行高 × 0.5，且 80% 落在某一列的范围内
CONTINUE_GAP_RATIO = 0.5
CONTINUE_OVERLAP = 0.8
# 正文（多栏排版）判别
PROSE_MIN_ROWS = 3
PROSE_LEN_HIGH = 18
PROSE_LEN_MID = 12
PROSE_FILL = 0.85
PROSE_PUNCT = 0.45
PROSE_SCORE = 3
PUNCT_END = "，。；：！？、,.;:!?"

_CJK_RANGES = (
    (0x4E00, 0x9FFF),
    (0x3040, 0x30FF),
    (0xAC00, 0xD7AF),
    (0x3000, 0x303F),
    (0xFF00, 0xFFEF),
)


def _is_cjk(ch: str) -> bool:
    code = ord(ch)
    return any(lo <= code <= hi for lo, hi in _CJK_RANGES)


def _join_text(left: str, right: str) -> str:
    """拼接同一格内的两段文字：中日韩文字之间不加空格，其余加空格。"""
    if not left:
        return right
    if not right:
        return left
    if _is_cjk(left[-1]) and _is_cjk(right[0]):
        return left + right
    return left + " " + right


def _median(values) -> float:
    values = list(values)
    return median(values) if values else 0.0


def _median_sorted(values) -> float:
    n = len(values)
    if not n:
        return 0.0
    mid = n // 2
    return values[mid] if n % 2 else (values[mid - 1] + values[mid]) / 2


def group_rows(items):
    """按纵坐标把块聚成行。items = [(bbox, text)]，返回 [[下标...], ...]。"""
    order = sorted(range(len(items)), key=lambda i: items[i][0][1])
    rows = []
    for i in order:
        box = items[i][0]
        if rows:
            row = rows[-1]
            top = min(items[j][0][1] for j in row)
            bottom = max(items[j][0][3] for j in row)
            overlap = min(bottom, box[3]) - max(top, box[1])
            low = min(bottom - top, box[3] - box[1])
            if low > 0 and overlap >= low * ROW_OVERLAP_RATIO:
                row.append(i)
                continue
        rows.append([i])
    for row in rows:
        row.sort(key=lambda j: items[j][0][0])
    return rows


def _overlap_ratio(a, b) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    small = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return (w * h) / small if small > 0 else 0.0


def merge_cells(items, row):
    """行内按水平间距合并成单元格。返回 [{"box", "text"}]。"""
    heights = [items[j][0][3] - items[j][0][1] for j in row]
    threshold = max(_median(heights) * CELL_MERGE_RATIO, 1.0)
    cells = []
    for j in row:  # row 已按 x 排序
        box, text = items[j]
        if cells and _overlap_ratio(cells[-1]["box"], box) >= DUPLICATE_OVERLAP:
            continue  # 同一格的重复检测
        if cells and box[0] - cells[-1]["box"][2] <= threshold:
            cell = cells[-1]
            cell["text"] = _join_text(cell["text"], text)
            cell["box"] = (
                cell["box"][0],
                min(cell["box"][1], box[1]),
                max(cell["box"][2], box[2]),
                max(cell["box"][3], box[3]),
            )
        else:
            cells.append({"box": tuple(box), "text": text})
    return cells


def _col_bounds(col):
    return _median_sorted(col["left"]), _median_sorted(col["right"])


def _cell_col_fit(cell, bounds, height):
    cl, cr = bounds
    x0, x1 = cell["box"][0], cell["box"][2]
    width = max(x1 - x0, 1.0)
    col_width = max(cr - cl, 1.0)
    overlap = min(x1, cr) - max(x0, cl)
    ratio = max(overlap, 0.0) / min(width, col_width)
    dist = abs((x0 + x1) / 2 - (cl + cr) / 2)
    tol = max(col_width * COL_CENTER_RATIO, height * COL_HEIGHT_RATIO, 2.0)
    return ratio >= COL_OVERLAP_RATIO or dist <= tol, ratio


def _map_cells(cells, cols, height, loose=False):
    """把一行单元格分配到各列；分配不下返回 None。"""
    bounds = [_col_bounds(o) for o in cols]
    mapping = []
    start = 0
    for cell in cells:
        best, best_ratio = None, 0.0
        for ci in range(start, len(bounds)):
            b = bounds[ci]
            if best is not None and b[0] > cell["box"][2] and not loose:
                break
            if loose:
                col_width = max(b[1] - b[0], 1.0)
                dist = abs((cell["box"][0] + cell["box"][2]) / 2 - (b[0] + b[1]) / 2)
                ok = dist <= max(col_width * 1.2, height * 2.0, 2.0)
                ratio = 1.0 - dist / max(col_width, 1.0)
            else:
                ok, ratio = _cell_col_fit(cell, b, height)
            if ok and (best is None or ratio > best_ratio):
                best, best_ratio = ci, ratio
        if best is None:
            return None
        mapping.append(best)
        start = best + 1
    return mapping


def _header_fits(cells, cols, height):
    mapping = _map_cells(cells, cols, height, loose=True)
    if mapping is None:
        return False
    bounds = [_col_bounds(o) for o in cols]
    for cell, ci in zip(cells, mapping):
        _, ratio = _cell_col_fit(cell, bounds[ci], height)
        if ratio >= HEADER_OVERLAP:
            continue
        width = cell["box"][2] - cell["box"][0]
        col_width = bounds[ci][1] - bounds[ci][0]
        if width <= col_width * HEADER_WIDTH_RATIO:
            continue
        return False
    return True


def _new_region(r, cells, height):
    return {
        "rows": [[r, list(range(len(cells)))]],
        "cols": [{"left": [c["box"][0]], "right": [c["box"][2]]} for c in cells],
        "tops": [min(c["box"][1] for c in cells)],
        "bottoms": [max(c["box"][3] for c in cells)],
        "height": height,
        "extra": [],
        "span": None,
    }


def _is_detached(region, cells):
    top = min(c["box"][1] for c in cells)
    gap = top - region["bottoms"][-1]
    pitches = [
        region["tops"][i] - region["tops"][i - 1] for i in range(1, len(region["tops"]))
    ]
    pitch = median(pitches) if pitches else region["height"] * 3
    limit = max(pitch * GAP_SPLIT_RATIO, region["height"] * GAP_SPLIT_HEIGHT)
    return gap > limit


def _add_continuation(region, r, cell):
    gap = cell["box"][1] - region["bottoms"][-1]
    if gap > region["height"] * CONTINUE_GAP_RATIO:
        return False
    width = max(cell["box"][2] - cell["box"][0], 1.0)
    for ci, obs in enumerate(region["cols"]):
        cl, cr = _col_bounds(obs)
        overlap = min(cell["box"][2], cr) - max(cell["box"][0], cl)
        if overlap >= width * CONTINUE_OVERLAP:
            region["extra"].append(
                {"row": len(region["rows"]) - 1, "col": ci, "text": cell["text"], "index": r}
            )
            region["bottoms"][-1] = max(region["bottoms"][-1], cell["box"][3])
            return True
    return False


def _add_single_row(region, r, cell):
    bounds = [_col_bounds(o) for o in region["cols"]]
    x0, x1 = cell["box"][0], cell["box"][2]
    for ci, (cl, cr) in enumerate(bounds):
        left_limit = (bounds[ci - 1][1] + cl) / 2 if ci > 0 else float("-inf")
        right_limit = (
            (cr + bounds[ci + 1][0]) / 2 if ci < len(bounds) - 1 else float("inf")
        )
        if x0 < left_limit or x1 > right_limit:
            continue
        ok, _ = _cell_col_fit(cell, (cl, cr), region["height"])
        if ok:
            region["rows"].append([r, [ci]])
            region["tops"].append(cell["box"][1])
            region["bottoms"].append(cell["box"][3])
            return True
    return False


def _add_span_row(region, r, cell):
    left = _col_bounds(region["cols"][0])[0]
    right = _col_bounds(region["cols"][-1])[1]
    margin = region["height"]
    if cell["box"][0] < left - margin or cell["box"][2] > right + margin:
        return False
    region["rows"].append([r, [0]])
    region["tops"].append(cell["box"][1])
    region["bottoms"].append(cell["box"][3])
    region["span"] = len(region["rows"]) - 1
    return True


def _detect_regions(rows_cells):
    regions = []
    cur = None
    for r, cells in enumerate(rows_cells):
        if len(cells) < MIN_COLS:
            if cur is not None and len(cells) == 1 and not _is_detached(cur, cells):
                if _add_continuation(cur, r, cells[0]):
                    continue
                if _add_single_row(cur, r, cells[0]) or _add_span_row(cur, r, cells[0]):
                    continue
            cur = None
            continue
        height = _median([c["box"][3] - c["box"][1] for c in cells])
        if cur is None:
            cur = _new_region(r, cells, height)
            regions.append(cur)
            continue
        if _is_detached(cur, cells):
            cur = _new_region(r, cells, height)
            regions.append(cur)
            continue
        mapping = _map_cells(cells, cur["cols"], cur["height"])
        if mapping is None:
            cur = _new_region(r, cells, height)
            regions.append(cur)
            continue
        cur["rows"].append([r, mapping])
        cur["tops"].append(min(c["box"][1] for c in cells))
        cur["bottoms"].append(max(c["box"][3] for c in cells))
        cur["span"] = None
        for ci, cell in zip(mapping, cells):
            col = cur["cols"][ci]
            insort(col["left"], cell["box"][0])
            insort(col["right"], cell["box"][2])
    for reg in regions:  # 末尾孤零零的跨列行多半是表格下方的一行字
        if reg["span"] is not None and reg["span"] == len(reg["rows"]) - 1:
            reg["rows"].pop()
            reg["tops"].pop()
            reg["bottoms"].pop()
            reg["span"] = None
    return regions


def _drop_fake_header(region, rows_cells):
    rows = region["rows"]
    if len(rows) < 3:
        return rows
    if any(e["row"] == 0 for e in region["extra"]):
        return rows
    cols = [{"left": [], "right": []} for _ in region["cols"]]
    for r, mapping in rows[1:]:
        for ci, cell in zip(mapping, rows_cells[r]):
            insort(cols[ci]["left"], cell["box"][0])
            insort(cols[ci]["right"], cell["box"][2])
    if not all(c["left"] for c in cols):
        return rows
    if not _header_fits(rows_cells[rows[0][0]], cols, region["height"]):
        return rows[1:]
    return rows


def _is_prose(region, rows_cells, rows):
    if len(rows) < PROSE_MIN_ROWS:
        return False
    bounds = [_col_bounds(o) for o in region["cols"]]
    lengths, fills = [], []
    punct = 0
    for r, mapping in rows:
        for ci, cell in zip(mapping, rows_cells[r]):
            text = cell["text"]
            if not text:
                continue
            lengths.append(len(text))
            cl, cr = bounds[ci]
            fills.append((cell["box"][2] - cell["box"][0]) / max(cr - cl, 1.0))
            if text[-1] in PUNCT_END:
                punct += 1
    if not lengths:
        return False
    mid = median(sorted(lengths))
    score = 2 if mid >= PROSE_LEN_HIGH else (1 if mid >= PROSE_LEN_MID else 0)
    if median(sorted(fills)) >= PROSE_FILL:
        score += 1
    if punct >= len(lengths) * PROSE_PUNCT:
        score += 1
    return score >= PROSE_SCORE


def _build_table(region, rows_cells):
    rows = region["rows"]
    if len(rows) < MIN_ROWS:
        return None
    ncol = len(region["cols"])
    grid, boxes = [], []
    for r, mapping in rows:
        row = [""] * ncol
        box_row = [None] * ncol
        for ci, cell in zip(mapping, rows_cells[r]):
            row[ci] = cell["text"]
            box_row[ci] = tuple(cell["box"])
        grid.append(row)
        boxes.append(box_row)
    for extra in region["extra"]:
        row = grid[extra["row"]]
        row[extra["col"]] = _join_text(row[extra["col"]], extra["text"])
    keep = _drop_fake_header(region, rows_cells)
    if len(keep) < len(rows):
        offset = len(grid) - len(keep)
        grid = grid[offset:]
        boxes = boxes[offset:]
        rows = keep
    if len(rows) < MIN_ROWS:
        return None
    if _is_prose(region, rows_cells, rows):
        return None
    return {
        "rowIndexes": [r for r, _ in rows],
        "extraRows": [e["index"] for e in region["extra"]],
        "header": grid[0],
        "rows": grid[1:],
        "header_boxes": boxes[0],
        "row_boxes": boxes[1:],
    }


def reconstruct_tables(items):
    """从块列表重建表格。

    :param items: ``[((x0, y0, x1, y1), text), ...]``
    :return: 表格列表，每项含 ``header``/``rows``/``header_boxes``/``row_boxes``/
             ``rowIndexes``/``extraRows``；不像表格时返回空列表。
    """
    items = [(tuple(box), text) for box, text in items if text]
    if len(items) < MIN_ROWS * MIN_COLS:
        return []
    groups = group_rows(items)
    rows_cells = [merge_cells(items, row) for row in groups]
    tables = []
    for region in _detect_regions(rows_cells):
        table = _build_table(region, rows_cells)
        if table:
            tables.append(table)
    return tables
