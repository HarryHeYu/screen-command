"""表格结构重建核心的单元测试（块级输入，纯几何）。"""

from __future__ import annotations

import random

import pytest

from screen_command.table.core import reconstruct_tables


def tb(x0: float, y0: float, x1: float, y1: float, text: str):
    return ((x0, y0, x1, y1), text)


def grid(rows, xs, y0=100, row_h=40, h=26):
    items = []
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            if not text:
                continue
            items.append(tb(xs[c], y0 + r * row_h, xs[c] + 60, y0 + r * row_h + h, text))
    return items


COLS = [30, 200, 360, 520]
ROWS = [["城市", "销量", "同比", "负责人"]] + [
    ["北京", "1280", "12%", "张三"],
    ["上海", "1093", "8%", "李四"],
]


class TestBasics:
    def test_single_table(self):
        tables = reconstruct_tables(grid(ROWS, COLS))
        assert len(tables) == 1
        assert tables[0]["header"] == ["城市", "销量", "同比", "负责人"]
        assert tables[0]["rows"][0] == ["北京", "1280", "12%", "张三"]
        assert len(tables[0]["header_boxes"]) == 4

    def test_shuffled_input_same_result(self):
        items = grid(ROWS, COLS)
        shuffled = items[:]
        random.Random(7).shuffle(shuffled)
        assert reconstruct_tables(shuffled) == reconstruct_tables(items)

    def test_empty_and_single(self):
        assert reconstruct_tables([]) == []
        assert reconstruct_tables([tb(0, 0, 10, 10, "唯一")]) == []

    def test_single_column_is_not_table(self):
        items = [tb(40, 40 + i * 40, 400, 66 + i * 40, "第%d行" % i) for i in range(4)]
        assert reconstruct_tables(items) == []


class TestRegions:
    def test_two_tables_different_columns(self):
        items = grid([["A", "B", "C"], ["1", "2", "3"], ["4", "5", "6"]], [40, 180, 320], y0=60)
        items += grid([["X", "Y"], ["7", "8"], ["9", "10"]], [40, 300], y0=260)
        tables = reconstruct_tables(items)
        assert len(tables) == 2
        assert tables[0]["header"] == ["A", "B", "C"]
        assert tables[1]["header"] == ["X", "Y"]

    def test_blank_cell_keeps_column(self):
        rows = [["项目", "金额", "占比"], ["收入", "", "62%"], ["成本", "400", "25%"]]
        tables = reconstruct_tables(grid(rows, [30, 200, 360]))
        assert tables[0]["rows"][0] == ["收入", "", "62%"]

    def test_section_row_inside_table(self):
        items = [
            tb(40, 40, 90, 66, "项目"),
            tb(200, 40, 260, 66, "金额"),
            tb(40, 80, 90, 106, "收入"),
            tb(200, 80, 260, 106, "1000"),
            tb(40, 120, 260, 146, "以下为成本部分"),
            tb(40, 160, 90, 186, "成本"),
            tb(200, 160, 260, 186, "400"),
        ]
        tables = reconstruct_tables(items)
        assert tables[0]["rows"][1][0] == "以下为成本部分"
        assert tables[0]["rows"][2] == ["成本", "400"]

    def test_trailing_line_not_absorbed(self):
        items = grid([["项目", "金额"], ["收入", "1000"]], [30, 200], y0=40)
        items.append(tb(30, 120, 260, 146, "数据来源：统计局"))
        tables = reconstruct_tables(items)
        assert tables[0]["rowIndexes"] == [0, 1]


class TestRobustness:
    def test_duplicate_block(self):
        items = grid([["名称", "数量"], ["苹果", "3"]], [40, 200], y0=40)
        items.append(tb(41, 41, 100, 67, "名称"))
        tables = reconstruct_tables(items)
        assert tables[0]["header"] == ["名称", "数量"]

    def test_tight_columns_not_merged(self):
        """列距只有 9px 时，两列不能被并成一格。"""
        items = [
            tb(20, 30, 110, 64, "Afternoon"),
            tb(119, 30, 200, 64, "Evening"),
            tb(20, 74, 80, 107, "Mon"),
            tb(119, 74, 190, 107, "Lab"),
        ]
        tables = reconstruct_tables(items)
        assert len(tables) == 1
        assert tables[0]["header"] == ["Afternoon", "Evening"]

    def test_wrapped_cell_merged(self):
        items = [
            tb(48, 60, 108, 86, "条款"),
            tb(168, 60, 368, 86, "内容"),
            tb(48, 100, 108, 126, "第二条"),
            tb(168, 100, 368, 126, "本条用于说明赔付方式"),
            tb(168, 126, 300, 152, "以及免责情形"),
        ]
        tables = reconstruct_tables(items)
        assert tables[0]["rows"][0][1] == "本条用于说明赔付方式以及免责情形"

    def test_prose_rejected(self):
        items = []
        line = "随着深度学习技术的快速发展，文本识别在移动端"
        for i in range(4):
            items.append(tb(40, 40 + i * 34, 420, 66 + i * 34, line))
            items.append(tb(580, 40 + i * 34, 960, 66 + i * 34, line[::-1]))
        assert reconstruct_tables(items) == []

    def test_zero_size_boxes_do_not_crash(self):
        items = [tb(10, 10, 10, 10, "a"), tb(20, 10, 20, 10, "b")]
        assert reconstruct_tables(items) == []
