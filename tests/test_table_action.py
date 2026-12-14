"""表格 action 的集成测试：词框 → 表格 → 三种格式。"""

from __future__ import annotations

import json

import pytest

from screen_command.actions import ActionContext, TableToMarkdownAction
from screen_command.ocr import MockOcrProvider
from screen_command.ocr.base import OcrResult, WordBox


def wb(text, x0, y0, x1, y1):
    return WordBox(text=text, x0=x0, y0=y0, x1=x1, y1=y1)


def result_with_boxes(boxes, lines=None):
    texts = [" ".join(w.text for w in row) for row in boxes]
    return OcrResult(
        text="\n".join(texts),
        lines=lines or texts,
        provider="mock",
        word_boxes=boxes,
    )


def run(monkeypatch, boxes, lines=None):
    monkeypatch.setattr(
        MockOcrProvider, "recognize",
        lambda self, png, language=None: result_with_boxes(boxes, lines),
    )
    return TableToMarkdownAction(MockOcrProvider()).execute(ActionContext(image_png=b"i"))


ONE_TABLE = [
    [wb("Name", 20, 30, 70, 60), wb("Qty", 200, 30, 240, 60)],
    [wb("Apple", 20, 74, 90, 106), wb("3", 200, 74, 212, 106)],
    [wb("Banana", 20, 118, 100, 150), wb("12", 200, 118, 224, 150)],
]

TWO_TABLES = ONE_TABLE + [
    [wb("Device", 20, 260, 90, 290), wb("Count", 220, 260, 280, 290)],
    [wb("Printer", 20, 304, 100, 334), wb("2", 220, 304, 232, 334)],
    [wb("Scanner", 20, 348, 100, 378), wb("1", 220, 348, 232, 378)],
]


class TestSingleTable:
    def test_basic(self, monkeypatch):
        r = run(monkeypatch, ONE_TABLE)
        assert r.ok
        assert r.data["table_count"] == 1
        assert r.data["header"] == ["Name", "Qty"]
        assert r.data["rows"][0] == ["Apple", "3"]
        assert "| Name | Qty |" in r.text

    def test_json_stays_record_list(self, monkeypatch):
        r = run(monkeypatch, ONE_TABLE)
        payload = json.loads(r.data["formats"]["JSON"])
        assert payload[0] == {"Name": "Apple", "Qty": "3"}

    def test_tables_carry_boxes(self, monkeypatch):
        r = run(monkeypatch, ONE_TABLE)
        table = r.data["tables"][0]
        assert table["header_boxes"][0] is not None
        assert table["row_boxes"][0][1][0] is not None


class TestMultipleTables:
    def test_table_count_and_markdown(self, monkeypatch):
        r = run(monkeypatch, TWO_TABLES)
        assert r.ok
        assert r.data["table_count"] == 2
        assert r.text.count("| --- |") == 2
        assert "| Device | Count |" in r.text

    def test_json_wrapped_for_multiple(self, monkeypatch):
        r = run(monkeypatch, TWO_TABLES)
        # 旧版单表 JSON 表达不了多表，这里不提供，避免静默丢表
        assert "JSON" not in r.data["formats"]
        payload = json.loads(r.data["formats"]["JSON-Structured"])
        assert payload["schema"] == "screen-command/table@1"
        assert payload["table_count"] == 2
        assert len(payload["tables"]) == 2

    def test_top_level_fields_follow_first_table(self, monkeypatch):
        r = run(monkeypatch, TWO_TABLES)
        assert r.data["header"] == ["Name", "Qty"]
        assert r.data["col_count"] == 2


class TestFallback:
    def test_no_boxes_falls_back_to_text(self, monkeypatch):
        monkeypatch.setattr(
            MockOcrProvider, "recognize",
            lambda self, png, language=None: OcrResult(
                text="Name  Qty\nApple  3",
                lines=["Name  Qty", "Apple  3"],
                provider="mock",
            ),
        )
        r = TableToMarkdownAction(MockOcrProvider()).execute(ActionContext(image_png=b"i"))
        assert r.ok
        assert r.data["table_count"] == 1
        assert r.data["header"] == ["Name", "Qty"]

    def test_not_a_table(self, monkeypatch):
        monkeypatch.setattr(
            MockOcrProvider, "recognize",
            lambda self, png, language=None: OcrResult(
                text="just a sentence", lines=["just a sentence"], provider="mock"
            ),
        )
        r = TableToMarkdownAction(MockOcrProvider()).execute(ActionContext(image_png=b"i"))
        assert not r.ok
        assert "未识别到表格" in r.error
