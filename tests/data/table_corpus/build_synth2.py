"""补充合成样本：参数化组合，覆盖列数 / 对齐 / 空白 / 行数 / 非表格内容。"""

import random

import build
from build import add_paragraph, add_table, block, save


def rows_for(k, n):
    head = ["H%d" % (i + 1) for i in range(k)]
    body = []
    for r in range(n):
        row = []
        for c in range(k):
            if c == 0:
                row.append("r%dc%d" % (r + 1, c + 1))
            elif c % 2:
                row.append(str(100 + r * 7 + c))
            else:
                row.append("%d.%d%%" % (r + 1, c))
        body.append(row)
    return [head] + body


def cols_for(k):
    return [110 + (i % 3) * 30 for i in range(k)]


def main():
    names = []
    random.seed(99)

    # 列数 × 对齐 × 空白
    for k in (2, 3, 4, 5):
        for tag, align in (
            ("l", ["left"] * k),
            ("r", ["right"] * k),
            ("x", ["left"] + ["center"] * max(k - 2, 0) + (["right"] if k > 1 else [])),
        ):
            for btag, blank in (("n", set()), ("b", {(1, k - 1), (2, 0)})):
                blocks = []
                rows = rows_for(k, 3)
                t = add_table(blocks, 40, 60, cols_for(k), rows, align=align[: len(rows[0])], blank=blank)
                names.append(save("syn_k%d_%s_%s" % (k, tag, btag), "table", blocks, [t]))

    # 行数
    for n in (1, 2, 6, 10):
        blocks = []
        t = add_table(blocks, 40, 60, [110, 140, 120], rows_for(3, n))
        names.append(save("syn_rows%d" % n, "table", blocks, [t]))

    # 行距密 / 疏
    for tag, rh in (("dense", 32), ("sparse", 60)):
        blocks = []
        t = add_table(blocks, 40, 60, [110, 140, 120], rows_for(3, 4), row_h=rh)
        names.append(save("syn_%s" % tag, "table", blocks, [t]))

    # 三栏正文 / 短句双栏 / 单栏
    long_lines = [
        "这一节讨论实验设置与评测指标，所有模型均在同样的硬件上运行。",
        "训练数据来自三个公开数据集，验证集与测试集互不重叠。",
        "为了避免随机性带来的影响，每组配置重复三次并取平均值。",
        "评测采用准确率、召回率与 F1 三个指标，取三次结果的均值。",
    ]
    blocks = []
    for i, line in enumerate(long_lines):
        for c in range(3):
            x = 40 + c * 460
            blocks.append(block(x, 40 + i * 34, x + 420, 66 + i * 34, line))
    names.append(save("syn_prose3", "prose", blocks, []))

    # 键值对（键短值长）
    blocks = []
    kv = [("超时时间", "连接超时与读取超时的秒数，默认 30 秒"),
          ("最大重试次数", "失败后重试的次数上限"),
          ("并发数", "同时处理的请求数量"),
          ("缓存大小", "本地缓存占用的最大空间")]
    for i, (k, v) in enumerate(kv):
        blocks.append(block(40, 40 + i * 40, 200, 64 + i * 40, k))
        blocks.append(block(240, 40 + i * 40, 640, 64 + i * 40, v))
    names.append(save("syn_kv_long", "prose", blocks, []))

    # 单列项目列表
    blocks = []
    items = ["1. 安装依赖", "2. 初始化配置", "3. 启动服务", "4. 验证接口", "5. 查看日志"]
    for i, line in enumerate(items):
        blocks.append(block(40, 40 + i * 34, 420, 62 + i * 34, line))
    names.append(save("syn_list1", "prose", blocks, []))

    # 代码块
    blocks = []
    code = ["def run(path):", "    data = load(path)", "    return parse(data)", "",
            "if __name__ == '__main__':", "    run(sys.argv[1])"]
    for i, line in enumerate(code):
        if not line:
            continue
        blocks.append(block(40, 40 + i * 26, 40 + len(line) * 12, 62 + i * 26, line))
    names.append(save("syn_code", "prose", blocks, []))

    # 页眉 + 表格
    blocks = [block(40, 20, 320, 46, "Quarterly Report 2024")]
    t = add_table(blocks, 40, 80, [110, 140, 120], rows_for(3, 3))
    names.append(save("syn_page_header", "table", blocks, [t]))

    # 只有表头一行（不合格表格）
    blocks = []
    add_table(blocks, 40, 60, [110, 140], [["Name", "Qty"]])
    names.append(save("syn_header_only", "prose", blocks, []))

    # 重复块 / 零高度块
    blocks = []
    t = add_table(blocks, 40, 60, [120, 140], [["名称", "数量"], ["苹果", "3"], ["香蕉", "12"]])
    blocks.append(block(40, 62, 90, 86, "名称"))
    names.append(save("syn_duplicate2", "table", blocks, [t]))

    blocks = []
    blocks.append(block(40, 60, 120, 60, "零高度"))
    blocks.append(block(200, 60, 300, 60, "另一块"))
    blocks.append(block(40, 90, 120, 116, "正常"))
    blocks.append(block(200, 90, 300, 116, "正常2"))
    names.append(save("syn_zero_height", "prose", blocks, []))

    print("新增合成样本 %d" % len(names))
    return names


if __name__ == "__main__":
    main()
