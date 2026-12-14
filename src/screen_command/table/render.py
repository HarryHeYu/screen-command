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


def to_records(table: dict) -> list[dict]:
    """把一张表转成「表头 → 值」的字典列表。"""
    header = table["header"]
    return [dict(zip(header, row)) for row in table["rows"]]


def to_json(tables: list[dict], include_boxes: bool = False) -> str:
    if len(tables) == 1 and not include_boxes:
        return json.dumps(to_records(tables[0]), ensure_ascii=False, indent=2)
    payload = []
    for table in tables:
        item = {"header": table["header"], "rows": table["rows"]}
        if include_boxes:
            item["header_boxes"] = table.get("header_boxes")
            item["row_boxes"] = table.get("row_boxes")
        payload.append(item)
    return json.dumps({"tables": payload}, ensure_ascii=False, indent=2)


def all_formats(tables: list[dict], include_boxes: bool = False) -> dict[str, str]:
    """一次生成 action 需要的三种视图。"""
    return {
        "Markdown": to_markdown(tables),
        "CSV": to_csv(tables),
        "JSON": to_json(tables, include_boxes=include_boxes),
    }
