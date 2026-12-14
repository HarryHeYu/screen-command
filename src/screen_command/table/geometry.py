"""OCR 词级包围盒 → 表格核心需要的「块」。

Windows.Media.Ocr 返回的是词：一个单元格里可能有多个词（"New York"），
同一行里不同单元格之间只隔一段空白。如果直接把每个词当成一块，两列的
表格会被切成四列。所以先按行聚起来，再按「字宽」把相邻的词并成块。

并块的阈值取字宽而不是行高：中文/英文词间距大体是一个字宽以内，
单元格之间的距离通常明显更大。
"""

from __future__ import annotations

from ..ocr.base import WordBox
from .core import ROW_OVERLAP_RATIO, _join_text, _median

# 词间距超过 字宽 × 该比例，视为换到下一个单元格
CELL_GAP_RATIO = 0.6
# 词间距超过 行高 × 该比例，也视为换格（字号很大、字很窄时兜底）
CELL_GAP_HEIGHT_RATIO = 0.35


def _char_width(words: list[WordBox]) -> float:
    widths = [
        (w.x1 - w.x0) / len(w.text) for w in words if w.text and w.x1 > w.x0
    ]
    return _median(widths)


def _group_rows(words: list[WordBox]) -> list[list[WordBox]]:
    rows: list[list[WordBox]] = []
    for w in sorted(words, key=lambda w: (w.y0, w.x0)):
        placed = False
        for row in rows:
            top = min(x.y0 for x in row)
            bottom = max(x.y1 for x in row)
            overlap = min(bottom, w.y1) - max(top, w.y0)
            low = min(bottom - top, w.y1 - w.y0)
            if low > 0 and overlap >= low * ROW_OVERLAP_RATIO:
                row.append(w)
                placed = True
                break
        if not placed:
            rows.append([w])
    for row in rows:
        row.sort(key=lambda w: w.x0)
    return rows


def words_to_blocks(word_rows: list[list[WordBox]]) -> list[tuple[tuple[float, float, float, float], str]]:
    """把按行分组的词框并成单元格级的块，交给 :func:`reconstruct_tables`。"""
    words = [w for row in word_rows for w in row if w.text and w.x1 > w.x0]
    if not words:
        return []
    char_w = _char_width(words)
    blocks: list[tuple[tuple[float, float, float, float], str]] = []
    for row in _group_rows(words):
        row_h = _median([w.y1 - w.y0 for w in row])
        gap_limit = max(char_w * CELL_GAP_RATIO, row_h * CELL_GAP_HEIGHT_RATIO, 2.0)
        cell: list[WordBox] = [row[0]]
        for prev, w in zip(row, row[1:]):
            if w.x0 - prev.x1 > gap_limit:
                blocks.append(_as_block(cell))
                cell = [w]
            else:
                cell.append(w)
        blocks.append(_as_block(cell))
    return blocks


def _as_block(cell: list[WordBox]) -> tuple[tuple[float, float, float, float], str]:
    text = cell[0].text
    for w in cell[1:]:
        text = _join_text(text, w.text)
    box = (
        min(w.x0 for w in cell),
        min(w.y0 for w in cell),
        max(w.x1 for w in cell),
        max(w.y1 for w in cell),
    )
    return box, text
