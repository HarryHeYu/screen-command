"""补齐最后几个合成样本，并冻结语料清单。"""

import hashlib
import json
import os
import random

import build
from build import add_paragraph, add_table, block, save


def main():
    random.seed(2024)
    names = []
    rows = [["城市", "销量", "同比", "负责人"]] + [
        ["北京", "1280.5", "12.3%", "张三"],
        ["上海", "1093.2", "8.7%", "李四"],
        ["广州", "874.6", "-2.1%", "王五"],
        ["深圳", "1567.9", "21.4%", "赵六"],
    ]
    cols = [110, 170, 100, 120]

    blocks = []
    t = add_table(blocks, 40, 60, cols, rows, jitter=5)
    names.append(save("syn_jitter5", "table", blocks, [t]))

    blocks = []
    t = add_table(blocks, 40, 60, cols, rows)
    random.shuffle(blocks)
    names.append(save("syn_shuffled2", "table", blocks, [t]))

    blocks = []
    t1 = add_table(blocks, 40, 40, [100, 130, 100], [["项目", "金额", "占比"],
                                                    ["收入", "1000", "62%"]])
    t2 = add_table(blocks, 40, 230, [120, 160], [["设备", "数量"], ["打印机", "3"]])
    names.append(save("syn_two_stacked", "table", blocks, [t1, t2]))

    blocks = []
    add_paragraph(blocks, 40, 30, ["本节给出评测结果。"])
    t = add_table(blocks, 40, 110, cols, rows)
    fy = 110 + 5 * 40 + 60
    blocks.append(block(40, fy, 140, fy + 20, "第 2 页"))
    blocks.append(block(300, fy, 420, fy + 20, "内部资料"))
    names.append(save("syn_mixed2", "mixed", blocks, [t]))

    print("新增 %d" % len(names))
    return names


def freeze():
    fix = os.path.join(build.OUT)
    items = []
    digest = hashlib.sha256()
    for name in sorted(os.listdir(fix)):
        if not name.endswith(".json"):
            continue
        data = json.load(open(os.path.join(fix, name), encoding="utf-8"))
        digest.update(json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8"))
        items.append({"name": data["name"], "source": data["source"],
                      "split": data["split"], "kind": data["kind"]})
    manifest = {
        "count": len(items),
        "real": sum(1 for i in items if i["source"] == "real-ocr"),
        "synthetic": sum(1 for i in items if i["source"] == "synthetic"),
        "holdout": sum(1 for i in items if i["split"] == "holdout"),
        "train": sum(1 for i in items if i["split"] == "train"),
        "sha256": digest.hexdigest(),
        "items": items,
    }
    with open(os.path.join(os.path.dirname(fix), "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in manifest.items() if k != "items"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
    freeze()
