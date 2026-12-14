"""冻结语料上的回归：结构、单元格、正文误判都不能退步。

语料说明见 ``tests/data/table_corpus/README.md``。
"""

from __future__ import annotations

import json
from pathlib import Path

from screen_command.table.core import reconstruct_tables

DATA = Path(__file__).parent / "data" / "table_corpus"
FIX = DATA / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def items_of(fx: dict):
    out = []
    for b in fx["blocks"]:
        xs = [p[0] for p in b["box"]]
        ys = [p[1] for p in b["box"]]
        out.append(((min(xs), min(ys), max(xs), max(ys)), b["text"]))
    return out


def tune_metrics():
    table_ok = table_total = cell_hit = cell_total = prose_fp = prose = 0
    for path in sorted(FIX.glob("*.json")):
        fx = json.loads(path.read_text(encoding="utf-8"))
        detected = [[t["header"]] + t["rows"] for t in reconstruct_tables(items_of(fx))]
        expected = [[t["header"]] + t["rows"] for t in fx["tables"]]
        if fx["kind"] in ("table", "mixed"):
            table_total += 1
            table_ok += detected == expected
            for i in range(max(len(expected), len(detected))):
                exp = expected[i] if i < len(expected) else []
                det = detected[i] if i < len(detected) else []
                cell_total += max(sum(len(r) for r in exp), sum(len(r) for r in det))
                for r in range(max(len(exp), len(det))):
                    er = exp[r] if r < len(exp) else []
                    dr = det[r] if r < len(det) else []
                    for c in range(max(len(er), len(dr))):
                        if c < len(er) and c < len(dr) and er[c].strip() == dr[c].strip():
                            cell_hit += 1
        elif fx["kind"] == "prose":
            prose += 1
            prose_fp += bool(detected)
    return {
        "table_ok": table_ok,
        "table_total": table_total,
        "cell_hit": cell_hit,
        "cell_total": cell_total,
        "prose_fp": prose_fp,
        "prose": prose,
    }


def test_corpus_is_complete():
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    files = list(FIX.glob("*.json"))
    assert len(files) == manifest["count"] == 102
    assert manifest["real"] == 30 and manifest["synthetic"] == 72


def test_structure_regression():
    m = tune_metrics()
    assert m["table_total"] == 87
    assert m["table_ok"] == 87, "结构匹配退步：%d/%d" % (m["table_ok"], m["table_total"])
    assert m["cell_hit"] == m["cell_total"], "单元格命中退步：%d/%d" % (
        m["cell_hit"], m["cell_total"]
    )


def test_prose_not_turned_into_table():
    m = tune_metrics()
    assert m["prose_fp"] == 0, "%d/%d 份正文被认成了表格" % (m["prose_fp"], m["prose"])
