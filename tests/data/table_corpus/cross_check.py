"""双项目一致性对照：同一批几何输入，两边的核心是否给出同样的表格结构。

    python tests/data/table_corpus/cross_check.py --umi <UmiOCR-data/py_src>
"""

import argparse
import json
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--umi", required=True, help="Umi-OCR 的 UmiOCR-data/py_src 目录")
    args = ap.parse_args()

    sys.path.insert(0, args.umi)
    if "umi_log" not in sys.modules:
        fake = types.ModuleType("umi_log")

        class _L:
            def debug(self, *a, **k):
                pass

            info = warning = error = debug

        fake.logger = _L()
        sys.modules["umi_log"] = fake

    from ocr.tbpu.parser_tools.line_preprocessing import linePreprocessing
    from ocr.tbpu.parser_tools.table_parse import parseTables
    from screen_command.table.core import reconstruct_tables

    same = diff = skipped = 0
    diffs = []
    for name in sorted(os.listdir(FIX)):
        if not name.endswith(".json"):
            continue
        fx = json.load(open(os.path.join(FIX, name), encoding="utf-8"))
        if not fx["blocks"]:
            skipped += 1
            continue
        blocks = [
            {"box": [list(p) for p in b["box"]], "score": b.get("score", 0.9),
             "text": b["text"]}
            for b in fx["blocks"]
        ]
        items = [
            (tb["normalized_bbox"], tb["text"]) for tb in linePreprocessing(blocks)
        ]
        umi = parseTables(items)
        umi_tables = [] if not umi else [[t["header"]] + t["rows"] for t in umi["tables"]]
        sc_tables = [[t["header"]] + t["rows"] for t in reconstruct_tables(items)]
        if umi_tables == sc_tables:
            same += 1
        else:
            diff += 1
            diffs.append((fx["name"], umi_tables, sc_tables))

    print("样本 %d：结构一致 %d，不一致 %d，跳过 %d（空样本）"
          % (same + diff, same, diff, skipped))
    for name, a, b in diffs[:5]:
        print("==", name)
        print("  umi:", a)
        print("  sc :", b)
    return 0 if diff == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
