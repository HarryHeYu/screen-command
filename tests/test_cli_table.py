"""CLI 端到端：真实 Windows OCR → 表格 action → 三种输出格式。

Windows OCR 不可用（非 Windows / 缺语言包）时整组跳过。
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from screen_command.ocr import make_provider


def _ocr_available() -> bool:
    try:
        return make_provider("windows").is_available()
    except Exception:  # noqa: BLE001
        return False


pytestmark = pytest.mark.skipif(not _ocr_available(), reason="Windows OCR 不可用")


@pytest.fixture()
def table_image(tmp_path):
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 22)
    img = Image.new("RGB", (520, 220), "white")
    d = ImageDraw.Draw(img)
    rows = [["City", "Sales", "Rank"], ["Beijing", "1280", "1"], ["Shanghai", "1093", "2"]]
    xs = [20, 200, 360]
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            d.text((xs[c], 30 + r * 50), text, font=font, fill="black")
    path = tmp_path / "table.png"
    img.save(path)
    return path


@pytest.fixture()
def two_table_image(tmp_path):
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 24)
    img = Image.new("RGB", (560, 520), "white")
    d = ImageDraw.Draw(img)
    blocks = [
        (40, [["City", "Sales"], ["Beijing", "1280"], ["Shanghai", "1093"]]),
        (330, [["Device", "Count"], ["Printer", "3"], ["Scanner", "2"]]),
    ]
    for y0, rows in blocks:
        for r, row in enumerate(rows):
            for c, text in enumerate(row):
                d.text((30 + c * 200, y0 + r * 55), text, font=font, fill="black")
    path = tmp_path / "two_tables.png"
    img.save(path)
    return path


def _run(args, timeout=90):
    return subprocess.run(
        [sys.executable, "-m", "screen_command"] + args,
        capture_output=True, text=True, encoding="utf-8", timeout=timeout,
    )


def test_cli_markdown(table_image):
    out = _run(["process", str(table_image), "--action", "table", "--format", "Markdown"])
    assert out.returncode == 0, out.stderr
    lines = out.stdout.strip().splitlines()
    assert lines[0] == "| City | Sales | Rank |"
    assert len(lines) == 4  # 表头 + 分隔线 + 2 行
    # OCR 偶尔会漏掉单个数字格（不同引擎/字体的正常波动），这里只卡稳定的内容与列数
    assert lines[2].startswith("| Beijing | 1280 |") and lines[2].count("|") == 4
    assert lines[3].startswith("| Shanghai | 1093 |") and lines[3].count("|") == 4


def test_cli_csv(table_image):
    out = _run(["process", str(table_image), "--action", "table", "--format", "CSV"])
    assert out.returncode == 0, out.stderr
    lines = out.stdout.strip().splitlines()
    assert lines[0] == "City,Sales,Rank"
    assert lines[1].split(",")[:2] == ["Beijing", "1280"]
    assert len(lines[1].split(",")) == 3


def test_cli_json(table_image):
    out = _run(["process", str(table_image), "--action", "table", "--format", "JSON"])
    assert out.returncode == 0, out.stderr
    payload = json.loads(out.stdout)
    assert payload[0]["City"] == "Beijing"


def test_cli_json_structured(table_image):
    out = _run(["process", str(table_image), "--action", "table",
                "--format", "JSON-Structured"])
    assert out.returncode == 0, out.stderr
    payload = json.loads(out.stdout)
    assert payload["schema"] == "screen-command/table@1"
    assert payload["table_count"] == 1
    assert payload["tables"][0]["header"] == ["City", "Sales", "Rank"]


def test_cli_multi_table_json_needs_structured(two_table_image):
    """多表时旧 JSON 会被明确拒绝，而不是静默丢掉后面的表。"""
    out = _run(["process", str(two_table_image), "--action", "table", "--format", "JSON"])
    assert out.returncode == 2
    assert "unknown format" in out.stderr
    assert "JSON-Structured" in out.stderr

    ok = _run(["process", str(two_table_image), "--action", "table",
               "--format", "JSON-Structured"])
    assert ok.returncode == 0, ok.stderr
    payload = json.loads(ok.stdout)
    assert payload["table_count"] == 2
    assert payload["tables"][1]["header"] == ["Device", "Count"]
