"""表格重建：词级包围盒 → 结构化表格 → Markdown / CSV / JSON。

模块边界：

- :mod:`.geometry`  词级包围盒标准化成「块」，负责词与单元格的区分；
- :mod:`.core`      纯几何的表格结构重建（与 Umi-OCR 的 tbpu 表格方案同源）；
- :mod:`.render`    输出格式适配。

用法::

    from screen_command.table import build_tables, all_formats
    tables = build_tables(ocr_result.word_boxes)
    formats = all_formats(tables)
"""

from __future__ import annotations

from .core import reconstruct_tables
from .geometry import words_to_blocks
from .render import (
    all_formats,
    to_csv,
    to_json,
    to_markdown,
    to_records,
    to_structured_json,
)

__all__ = [
    "build_tables",
    "reconstruct_tables",
    "words_to_blocks",
    "all_formats",
    "to_csv",
    "to_json",
    "to_markdown",
    "to_records",
    "to_structured_json",
]


def build_tables(word_rows) -> list[dict]:
    """从 OCR 的词级包围盒重建表格（没有词框时返回空列表）。"""
    if not word_rows:
        return []
    return reconstruct_tables(words_to_blocks(word_rows))
