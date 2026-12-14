"""用仓库自带的 RapidOCR-json.exe 对图片做真实 OCR，输出 textBlocks（Umi-OCR 格式）。"""

import json
import os
import subprocess
import sys

ENGINE = os.environ.get(
    "UMI_OCR_ENGINE",
    r"Umi-OCR_Rapid\UmiOCR-data\plugins\win7_x64_RapidOCR-json",
)
EXE = os.path.join(ENGINE, "RapidOCR-json.exe")

ARGS = [
    "--det=ch_PP-OCRv3_det_infer.onnx",
    "--cls=ch_ppocr_mobile_v2.0_cls_infer.onnx",
    "--rec=rec_ch_PP-OCRv4_infer.onnx",
    "--keys=dict_chinese.txt",
    "--ensureAscii=0",
    "--doAngle=0",
    "--numThread=4",
]


def run(img_path):
    p = subprocess.run(
        [EXE, f"--image_path={img_path}"] + ARGS,
        cwd=ENGINE,
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    text = p.stdout.decode("utf-8", "ignore")
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            return json.loads(line)
    raise RuntimeError("no json output:\n" + text[:2000])


if __name__ == "__main__":
    res = run(sys.argv[1])
    print("code:", res["code"], "blocks:", len(res["data"]))
    for i, b in enumerate(res["data"]):
        box = b["box"]
        print(
            "%2d score=%.2f box=(%4d,%4d)-(%4d,%4d) %r"
            % (i, b["score"], box[0][0], box[0][1], box[2][0], box[2][1], b["text"])
        )
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
