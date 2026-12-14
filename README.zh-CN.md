# Screen Command

[English](README.md) | [简体中文](README.zh-CN.md)

> 🧰 **Agent Skill 版**：本工具已包装进 [skills-arsenal](https://github.com/HarryHeYu/skills-arsenal) 的 `screen-ocr` skill——在 ZCode / Claude Code 里直接说“读一下这张截图”即可触发。

框选屏幕上的任意区域，立即对内容执行 OCR、翻译、代码提取、解释报错等动作，结果直接可用。

它把「截图 → 保存 → 打开工具 → 上传 → 粘贴 → 输入指令」压缩成一次交互：看到什么，框什么，直接处理。

## 功能

- **框选截图**：全屏暗色遮罩上拖拽选区，实时显示选区尺寸，Esc 取消；支持多显示器与 DPI 缩放。
- **本地 OCR**：使用 Windows 内置 OCR 引擎（Windows.Media.Ocr），支持中英文，完全本地运行，无需联网。
- **动作系统**：识别文字（OCR）、复制文字、翻译、提取代码、转 Markdown、解释错误、保存截图，通过框选后的浮动菜单选择，数字键直选。
- **解释错误**：对报错输出做离线规则分析（Python traceback、CUDA OOM、git、Node.js、MSVC/MinGW、shell 错误），可选接入 LLM 增强。
- **公式转 LaTeX**：把 OCR 文本中的 Unicode 数学符号、上下标、希腊字母映射为 LaTeX，并转义特殊字符。
- **表格转 Markdown / CSV / JSON**：用词的包围盒重建表格（列对齐在 OCR 折叠空白后依然可用）。一页里的多张表会分开重建；空白格或漏检的格子留空，不会把后面的格子挤错位；JSON 里还带每格的坐标。
- **Quick Action**：`Alt+X` 框选后直接 OCR 并复制到剪贴板，不弹菜单。
- **测试 harness**：CLI 可对图片文件直接执行任意动作，自动化测试无需真实屏幕。

## 运行

依赖 Python 3.11–3.13（Windows 10 1809+）。所有依赖安装在项目内虚拟环境，不写入系统。

```bash
cd screen-command
python -m venv .venv
.venv\Scripts\python -m pip install -e .

# 启动（editable 安装后两种写法等价）
.venv\Scripts\python -m screen_command run
.venv\Scripts\screen_command run
```

启动后按 `Alt+W` 框选，或点击状态窗口的 Capture 按钮。快捷键为运行期注册，程序退出即释放，不修改任何系统设置。如果快捷键被其他软件占用，注册会失败并提示，Capture 按钮始终可用。

## 如何使用

1. **启动**：运行 `.venv\Scripts\python -m screen_command run`，屏幕上会出现一个置顶的状态窗口。
2. **框选**：按 `Alt+W`（或点状态窗口的 Capture 按钮），屏幕变暗并冻结当前画面；按住鼠标左键拖出一个矩形，松开即完成框选。拖拽过程中选区会恢复亮度并显示实际像素尺寸。按 `Esc`、右键或单击（不拖动）可随时取消。
3. **选择动作**：松开鼠标后，选区旁弹出动作菜单，点击动作或直接按数字键：

   | 键 | 动作 | 说明 |
   |---|---|---|
   | 1 | 识别文字 (OCR) | 框选内容转成纯文本 |
   | 2 | 复制文字 | OCR 后直接写入剪贴板 |
   | 3 | 翻译 | OCR 后翻译（需配置翻译 provider，未配置会提示） |
   | 4 | 提取代码 | 重建缩进、剥离行号，输出代码块 |
   | 5 | 转 Markdown | 按列表/链接/段落结构化 |
   | 6 | 解释错误 | 分析报错输出（本地规则，无需联网） |
   | 7 | 保存截图 | 把框选区域存为 PNG（唯一会写文件的动作） |
   | 8 | 公式转 LaTeX | 数学符号 / 上下标 / 希腊字母 → LaTeX |
   | 9 | 表格转 Markdown | 重建表格，输出 Markdown / CSV / JSON（结果窗内切换） |

4. **查看结果**：动作在后台执行，完成后弹出结果窗口——文本可选中，按钮有**复制**（写入剪贴板）、**编辑**（改为可编辑以便修改后再复制）、**重试**（重跑同一动作）、**其他动作**（对同一块选区换个动作，无需重新框选）、**关闭**。执行过程中状态窗口会出现"取消当前动作"按钮。当动作有多种格式（如表格的 Markdown / CSV / JSON）时，元信息旁会出现格式下拉，**复制**复制当前显示的格式。
5. **快捷路径**：`Alt+X` 跳过菜单——框选后自动 OCR 并把结果复制到剪贴板，适合高频的"复制屏幕文字"场景。

## CLI

```bash
screen_command run            # 启动 GUI
screen_command providers      # 查看可用 OCR provider 与语言包
screen_command process <img> --action ocr|copy_text|translate|code|markdown|explain|formula|table|save_image
    [--provider auto|windows|mock] [--language zh-Hans-CN]
    [--output result.txt] [--md] [--format Markdown|CSV|JSON]
    [--opt KEY VALUE ...]
```

`--format` 用于选择多格式结果中的某一种（表格：`Markdown` / `CSV` / `JSON`；公式：`LaTeX` / `LaTeX（显示式）`）；`--md` 在动作有 Markdown 视图时输出该视图。

## 快捷键

| 快捷键 | 行为 |
|---|---|
| `Alt+W` | 框选屏幕区域，弹出动作菜单 |
| `Alt+X` | 框选 → OCR → 复制到剪贴板 |

热键可在项目根目录 `config.toml` 里改（参考 `config.example.toml`）。查找顺序：环境变量 `SCREEN_COMMAND_CONFIG` → 当前工作目录 → 仓库根目录。若与输入法、音乐软件等常驻程序的全局热键冲突（启动时状态窗口会提示注册失败，部分失败会点名哪一组），换一组即可，无需改代码。

## 测试

```bash
.venv\Scripts\python -m pytest tests -v       # 单元与集成测试
.venv\Scripts\python scripts/e2e_smoke.py     # 真实屏幕全链路冒烟
```

测试图片由 `tests/make_fixtures.py` 生成（英文 / 中文 / 混合 / 终端报错 / 代码 / 小字号）。

## 质量预期

翻译、提取代码、转 Markdown、解释错误、公式转 LaTeX、表格提取均以 OCR 原始识别质量为上限，规则后处理（缩进重建、全角归一、行号剥离、符号映射、列重建）不做字符纠错。深色终端小号等宽字体存在典型混淆（`l↔1`、`O↔0`），识别要求高的场景建议框选更大区域、避开小字号和低对比度内容。选区跨多块屏幕时，按选区中心所在屏幕裁剪。

表格提取使用每个词的包围盒，因此即使 Windows OCR 把列间空白折叠，也能按几何位置还原列。同页上下两张列数不同、或中间隔着一行文字的表会分开重建；单元格里换到第二行的文字会并回上一行。如果选区其实是正文、列表或键值对，可能直接回「没识别到表格」——几何上站不住的时候不会硬凑一张表。英文（`en-US`）引擎对 ASCII 表格的识别通常优于中文引擎，命令行处理表格时可用 `--language en-US`。公式转 LaTeX 是尽力而为的文本转换，不是数学排版引擎。

表格的输出格式：`Markdown` 和 `CSV` 始终包含全部表格（多表之间空一行）。`JSON` 保持 v0.4 的形状——`{表头: 值}` 的记录数组——只在恰好一张表时提供；识别出多张表时它不会出现，调用方要它就会拿到一个列出可用格式的报错，而不是悄悄丢掉后面的表。`JSON-Structured` 始终提供，带 `schema: "screen-command/table@1"`、`table_count`，以及每张表的 `header`、`rows`、`header_boxes`、`row_boxes`（像素坐标；Windows OCR 不提供逐词置信度）。

## 隐私

默认 local-first：截图与 OCR 全部在本机完成，程序没有任何网络代码，不联网、不上传。翻译/LLM 动作基于 provider 抽象，项目未捆绑任何实现；未配置时相关动作显示明确的 unavailable 提示，其余功能不受影响。

## 项目结构

```
src/screen_command/
  capture.py        屏幕快照与区域裁剪（内存操作，不落盘）
  overlay.py        框选遮罩层
  hotkey.py         全局快捷键（进程生命周期内有效）
  app.py            状态机与流程编排
  providers.py      Translation / LLM provider 抽象
  ocr/              OCRProvider 抽象 + Windows OCR + Mock
  actions/          Action 抽象、注册表与各动作实现
  ui/               动作菜单 / 结果窗口 / 状态窗口
tests/              pytest 测试与测试图片生成
scripts/            e2e 冒烟脚本
docs/               ROADMAP / ARCHITECTURE / DECISIONS / REQUIREMENTS
```

设计细节见 [ARCHITECTURE.md](docs/ARCHITECTURE.md) 与 [DECISIONS.md](docs/DECISIONS.md)。
