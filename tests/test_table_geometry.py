"""词级包围盒 → 块级输入的适配测试。"""

from __future__ import annotations

from screen_command.ocr.base import WordBox
from screen_command.table.geometry import words_to_blocks


def wb(text, x0, x1, y=0, h=20):
    return WordBox(text=text, x0=x0, y0=y, x1=x1, y1=y + h)


def texts(blocks):
    return [t for _, t in blocks]


class TestWordsToBlocks:
    def test_multiword_cell_kept_together(self):
        rows = [
            [wb("New", 0, 30), wb("York", 34, 70), wb("100", 200, 230)],
            [wb("San", 0, 25, 30), wb("Francisco", 29, 110, 30), wb("200", 200, 230, 30)],
        ]
        assert texts(words_to_blocks(rows)) == [
            "New York", "100", "San Francisco", "200",
        ]

    def test_columns_split(self):
        rows = [[wb("Name", 0, 40), wb("Qty", 200, 230)]]
        assert texts(words_to_blocks(rows)) == ["Name", "Qty"]

    def test_rows_regrouped_by_y(self):
        """OCR 可能把每个词单独成行，按 y 重新聚行后仍应正确。"""
        rows = [
            [wb("Name", 0, 40, 0)],
            [wb("Qty", 200, 230, 0)],
            [wb("Apple", 0, 50, 30)],
            [wb("3", 200, 210, 30)],
        ]
        blocks = words_to_blocks(rows)
        assert len(blocks) == 4
        ys = sorted({round(box[1]) for box, _ in blocks})
        assert ys == [0, 30]

    def test_cjk_words_joined_without_space(self):
        rows = [[wb("销售", 0, 40), wb("额", 42, 62), wb("万元", 200, 240)]]
        assert texts(words_to_blocks(rows)) == ["销售额", "万元"]

    def test_empty(self):
        assert words_to_blocks([]) == []
        assert words_to_blocks([[]]) == []

    def test_zero_width_words_skipped(self):
        rows = [[wb("", 0, 0), wb("A", 10, 30), wb("B", 200, 220)]]
        assert texts(words_to_blocks(rows)) == ["A", "B"]
