"""在冻结语料上评测表格核心（只用 screen_command.table.core，不依赖 Qt / OCR）。

    python tests/data/table_corpus/bench.py [-v]
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")

from screen_command.table.core import reconstruct_tables  # noqa: E402


def norm(grid):
    return [[c.strip() for c in row] for row in grid]


def compare(expected, detected):
    hit = total = 0
    for i in range(max(len(expected), len(detected))):
        exp = [expected[i]["header"]] + expected[i]["rows"] if i < len(expected) else []
        det = detected[i] if i < len(detected) else []
        total += max(sum(len(r) for r in exp), sum(len(r) for r in det))
        for r in range(max(len(exp), len(det))):
            er = exp[r] if r < len(exp) else []
            dr = det[r] if r < len(det) else []
            for c in range(max(len(er), len(dr))):
                if c < len(er) and c < len(dr) and er[c].strip() == dr[c].strip():
                    hit += 1
    return hit, total


def run():
    cases = {}
    for name in sorted(os.listdir(FIX)):
        if not name.endswith(".json"):
            continue
        fx = json.load(open(os.path.join(FIX, name), encoding="utf-8"))
        items = []
        for b in fx["blocks"]:
            xs = [p[0] for p in b["box"]]
            ys = [p[1] for p in b["box"]]
            items.append(((min(xs), min(ys), max(xs), max(ys)), b["text"]))
        tables = reconstruct_tables(items)
        detected = [[t["header"]] + t["rows"] for t in tables]
        expected = [norm([t["header"]] + t["rows"]) for t in fx["tables"]]
        hit, total = compare(fx["tables"], detected)
        joined = "".join(
            "".join(t["header"]) + "".join("".join(r) for r in t["rows"]) for t in tables
        )
        keep = sum(1 for b in fx["blocks"] if b["text"] in joined) / max(len(fx["blocks"]), 1)
        cases[fx["name"]] = {
            "kind": fx["kind"],
            "split": fx["split"],
            "count_ok": len(detected) == len(fx["tables"]),
            "struct_ok": [norm(g) for g in detected] == expected,
            "cell_hit": hit,
            "cell_total": total,
            "text_keep": keep,
        }
    return cases


def summary(cases):
    tables = [n for n, c in cases.items() if c["kind"] in ("table", "mixed")]
    prose = [n for n, c in cases.items() if c["kind"] == "prose"]
    amb = [n for n, c in cases.items() if c["kind"] == "ambiguous"]
    hit = sum(cases[n]["cell_hit"] for n in tables)
    total = sum(cases[n]["cell_total"] for n in tables)
    return {
        "samples": len(cases),
        "table_samples": len(tables),
        "prose_samples": len(prose),
        "ambiguous_samples": len(amb),
        "count_ok": sum(cases[n]["count_ok"] for n in tables),
        "struct_ok": sum(cases[n]["struct_ok"] for n in tables),
        "cell_hit": hit,
        "cell_total": total,
        "prose_fp": sum(1 for n in prose if not cases[n]["struct_ok"]),
    }


if __name__ == "__main__":
    cases = run()
    s = summary(cases)
    print(
        "样本 %d：表格 %d，正文 %d，ambiguous %d"
        % (s["samples"], s["table_samples"], s["prose_samples"], s["ambiguous_samples"])
    )
    print("表格数量正确 %d/%d" % (s["count_ok"], s["table_samples"]))
    print("结构完全匹配 %d/%d" % (s["struct_ok"], s["table_samples"]))
    print(
        "单元格命中   %d/%d = %.2f%%"
        % (s["cell_hit"], s["cell_total"], 100.0 * s["cell_hit"] / max(s["cell_total"], 1))
    )
    print("正文误判     %d/%d" % (s["prose_fp"], s["prose_samples"]))
    if "-v" in sys.argv:
        for n in sorted(cases):
            c = cases[n]
            flag = "OK " if c["struct_ok"] or c["kind"] == "prose" else "BAD"
            print("  %s %-24s %s %s" % (flag, n, c["kind"], c["struct_ok"]))
