"""表格输出：Markdown / CSV / JSON。

输出契约（与 action 的 ``formats`` 一致）：

- Markdown：每张表一段，多张表之间空一行；单元格内的 ``|`` 与反斜杠会转义。
- CSV：标准库 ``csv.writer`` 生成，带引号处理；多张表之间空一行。
- JSON：
  - 只有一张表且未要求坐标时，输出「表头 → 值」的记录列表（与旧版一致）；
  - 多张表或要求坐标时，输出 ``{"tables": [...]}``，每项含 ``header`` / ``rows``
    （要求坐标时再加 ``header_boxes`` / ``row_boxes``）。
"""

from __future__ import annotations

import csv
import io
import json

SCHEMA = "screen-command/table@1"  # 结构化 JSON 的 schema 版本

PUNCT_ESCAPE = (("\\", "\\\\"), ("|", "\\|"))


def _escape_cell(text: str) -> str:
    for src, dst in PUNCT_ESCAPE:
        text = text.replace(src, dst)
    return text.replace("\n", " ").strip()


def to_markdown(tables: list[dict]) -> str:
    blocks = []
    for table in tables:
        header = table["header"]
        lines = ["| " + " | ".join(_escape_cell(c) for c in header) + " |"]
        lines.append("| " + " | ".join(["---"] * len(header)) + " |")
        for row in table["rows"]:
            lines.append("| " + " | ".join(_escape_cell(c) for c in row) + " |")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def to_csv(tables: list[dict]) -> str:
    blocks = []
    for table in tables:
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(table["header"])
        writer.writerows(table["rows"])
        blocks.append(buf.getvalue().rstrip("\n"))
    return "\n\n".join(blocks)


def unique_headers(header: list[str]) -> list[str]:
    """表头去重：重复的加 _2、_3，空表头补成 colN。

    不改 Markdown / CSV 里的表头，只用于 JSON 记录 —— 直接拿重复表头当键，
    后面的列会把前面的值覆盖掉，等于静默丢数据。
    """
    seen: dict[str, int] = {}
    out = []
    for i, name in enumerate(header):
        base = name.strip() or "col%d" % (i + 1)
        if base in seen:
            seen[base] += 1
            base = "%s_%d" % (base, seen[base])
        else:
            seen[base] = 0
        out.append(base)
    return out


def to_records(table: dict) -> list[dict]:
    """把一张表转成「表头 → 值」的字典列表（重复表头自动改名，不丢列）。"""
    keys = unique_headers(table["header"])
    return [dict(zip(keys, row)) for row in table["rows"]]


def to_json(tables: list[dict]) -> str:
    """旧版契约：单表的记录数组。只对「恰好一张表」有意义。"""
    if len(tables) != 1:
        raise ValueError("legacy JSON only supports exactly one table")
    return json.dumps(to_records(tables[0]), ensure_ascii=False, indent=2)


def to_structured_json(tables: list[dict]) -> str:
    """结构化契约：带 schema 版本，完整的表头 / 行 / 每格坐标。"""
    payload = {
        "schema": SCHEMA,
        "table_count": len(tables),
        "tables": [
            {
                "header": table["header"],
                "rows": table["rows"],
                "header_boxes": table.get("header_boxes"),
                "row_boxes": table.get("row_boxes"),
            }
            for table in tables
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def all_formats(tables: list[dict]) -> dict[str, str]:
    """一次生成 action 需要的几种视图。

    - Markdown / CSV：多张表按空行分隔；
    - JSON：旧版的单表记录数组，只有一张表时提供（多表无法用它完整表达，
      与其静默丢表，不如不提供这个键，让调用方显式选结构化格式）；
    - JSON-Structured：任何表数都给，带 schema 版本与每格坐标。
    """
    formats = {
        "Markdown": to_markdown(tables),
        "CSV": to_csv(tables),
        "JSON-Structured": to_structured_json(tables),
    }
    if len(tables) == 1:
        formats["JSON"] = to_json(tables)
    return formats
