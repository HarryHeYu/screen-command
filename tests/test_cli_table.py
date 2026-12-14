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


def _run(args, timeout=90):
    return subprocess.run(
        [sys.executable, "-m", "screen_command"] + args,
        capture_output=True, text=True, encoding="utf-8", timeout=timeout,
    )


def test_cli_markdown(table_image):
    out = _run(["process", str(table_image), "--action", "table", "--format", "Markdown"])
    assert out.returncode == 0, out.stderr
    assert "| City | Sales | Rank |" in out.stdout
    assert "| Beijing | 1280 | 1 |" in out.stdout


def test_cli_csv(table_image):
    out = _run(["process", str(table_image), "--action", "table", "--format", "CSV"])
    assert out.returncode == 0, out.stderr
    lines = out.stdout.strip().splitlines()
    assert lines[0] == "City,Sales,Rank"
    assert lines[1] == "Beijing,1280,1"


def test_cli_json(table_image):
    out = _run(["process", str(table_image), "--action", "table", "--format", "JSON"])
    assert out.returncode == 0, out.stderr
    payload = json.loads(out.stdout)
    assert payload[0]["City"] == "Beijing"
