"""表格输出适配测试：Markdown / CSV / JSON。"""

from __future__ import annotations

import csv
import io
import json

from screen_command.table.render import all_formats, to_csv, to_json, to_markdown, to_records


def table(header, rows, boxes=False):
    data = {"header": header, "rows": rows}
    if boxes:
        data["header_boxes"] = [[(0, 0, 10, 10)] * len(header)]
        data["row_boxes"] = [[[(0, 20, 10, 30)] * len(header)] for _ in rows]
    return data


class TestMarkdown:
    def test_basic(self):
        md = to_markdown([table(["A", "B"], [["1", "2"]])])
        assert md.splitlines()[0] == "| A | B |"
        assert md.splitlines()[1] == "| --- | --- |"
        assert md.splitlines()[2] == "| 1 | 2 |"

    def test_escape_pipe_and_backslash(self):
        md = to_markdown([table(["a|b"], [["x\\|y"]])])
        assert md.splitlines()[0] == "| a\\|b |"
        assert md.splitlines()[2] == "| x\\\\\\|y |"

    def test_newline_becomes_space(self):
        md = to_markdown([table(["h"], [["e\nf"]])])
        assert md.splitlines()[2] == "| e f |"

    def test_multiple_tables_separated(self):
        md = to_markdown([table(["A"], [["1"]]), table(["B"], [["2"]])])
        assert "\n\n| B |" in md


class TestCsv:
    def test_quoting(self):
        csv_text = to_csv([table(["A", "B"], [['x,y', 'he said "hi"'], ["line\nbreak", "z"]])])
        rows = list(csv.reader(io.StringIO(csv_text)))
        assert rows[0] == ["A", "B"]
        assert rows[1] == ["x,y", 'he said "hi"']
        assert rows[2] == ["line\nbreak", "z"]

    def test_multiple_tables(self):
        text = to_csv([table(["A"], [["1"]]), table(["B"], [["2"]])])
        assert text.count("A") == 1 and text.count("B") == 1
        assert "\n\nB\n" in text


class TestJson:
    def test_single_table_is_records(self):
        payload = json.loads(to_json([table(["A", "B"], [["1", "2"]])]))
        assert payload == [{"A": "1", "B": "2"}]

    def test_multi_table_wrapped(self):
        payload = json.loads(to_json([table(["A"], [["1"]]), table(["B"], [["2"]])]))
        assert payload["tables"][0]["header"] == ["A"]
        assert payload["tables"][1]["rows"] == [["2"]]

    def test_boxes_included_when_asked(self):
        payload = json.loads(to_json([table(["A"], [["1"]], boxes=True)], include_boxes=True))
        assert payload["tables"][0]["header_boxes"] == [[[0, 0, 10, 10]]]
        assert payload["tables"][0]["row_boxes"][0][0] == [[0, 20, 10, 30]]

    def test_records(self):
        assert to_records(table(["A", "B"], [["1", "2"]])) == [{"A": "1", "B": "2"}]


class TestAllFormats:
    def test_keys(self):
        formats = all_formats([table(["A"], [["1"]])])
        assert set(formats) == {"Markdown", "CSV", "JSON"}
        assert formats["Markdown"].startswith("| A |")
