# 架构

## 总览

```
┌────────────────────────────── UI 层 (Qt) ──────────────────────────────┐
│  OverlayWindow(per-screen)   ActionMenu(浮窗)   ResultWindow   StatusWindow │
└──────────────┬──────────────────────────────────────────┬──────────────┘
               │                                          │
┌──────────────▼───────────────────────┐   ┌──────────────▼──────────────┐
│            AppController             │   │        Action 层             │
│  状态机: Idle/Capturing/Choosing/    │──▶│  Action(ABC): id/name/...   │
│  Processing/ShowingResult            │   │   execute(CaptureContext)   │
└──────────────┬───────────────────────┘   │  → ActionResult(结构化)     │
               │                            └──────────────┬──────────────┘
┌──────────────▼───────────────────────┐                  │
│            Core 能力层                │                  │
│  capture: snapshot / crop (内存)      │   ┌──────────────▼──────────────┐
│  hotkey:  RegisterHotKey 线程         │   │         Provider 层          │
│  clipboard / filesave                 │   │  OCRProvider(ABC)            │
└──────────────────────────────────────┘   │   ├ WindowsOcrProvider       │
                                           │   └ MockOcrProvider          │
                                           └──────────────────────────────┘
```

原则：**UI 不直接依赖具体 provider 实现**；action 通过 provider 接口取能力；
core 能力（capture 等）与 UI 解耦，可被 CLI harness 复用。

## 关键数据流

### 框选 → OCR

```
hotkey/按钮触发
→ CaptureEngine.snapshot_all_screens()     # 每屏 QPixmap，冻结画面
→ 每屏显示 OverlayWindow(背景=快照+蒙层)
→ 用户拖拽 → 松开
→ CaptureEngine.crop(snapshot, region)     # 物理像素裁剪 → 内存 PNG bytes
→ ActionMenu 弹出（不等待 OCR）
→ 用户选 OCR → OCRAction.execute(ActionContext) -> ActionResult
→ OCRProvider.recognize() (后台线程)
→ ActionResult(text=...)
→ ResultWindow 显示
```

### CLI harness（无屏幕）

```
screen_command process img.png --action ocr
→ 读文件 → OCRAction → provider → 打印/保存结果
```

## 模块约定

| 模块 | 职责 | 禁止 |
|---|---|---|
| `capture.py` | 全屏快照、区域裁剪、物理像素输出 | 写临时文件 |
| `overlay.py` | 选区交互 | 调 provider |
| `ocr/base.py` | `OCRProvider` ABC、`OcrResult` | import 具体实现 |
| `table/geometry.py` | 词级包围盒 → 单元格级的块 | 做结构推断 |
| `table/core.py` | 纯几何的表格结构重建（与 Umi-OCR 同源） | 依赖 Qt / OCR |
| `table/render.py` | Markdown / CSV / JSON 输出 | 改结构 |
| `actions/base.py` | `Action` ABC、注册表、`ActionResult` | import UI |
| `ui/*` | 展示 | 直接 import winrt |

## ActionResult 结构化

```python
ActionResult:
  action_id: str
  ok: bool
  text: str            # 纯文本视图
  markdown: str|None   # 富文本视图
  data: dict           # action 特有（如 table 的 csv / word_boxes）
  error: str|None
  elapsed_ms: float
```

`data["formats"]`（可选）＝ `{格式名: 文本}`：动作产出多种格式时（表格的
Markdown/CSV/JSON、公式的 LaTeX/显示式），UI 用下拉切换、CLI 用 `--format` 选择。
UI 只消费 `text/markdown/formats`，复制/保存按 type 分发 —— 不允许 action 往 UI 塞裸字符串了事。

## OcrResult 与结构后处理

`OcrResult` 除 `text/lines` 外，provider 可提供 `word_boxes: list[list[WordBox]]`
（每行词的像素包围盒）。Windows OCR 会折叠列间空白、剥掉行首缩进，仅凭文本无法恢复结构；
缩进重建与表格列重建都依赖这些坐标。**注意 winrt 的 `Rect` 字段是小写 `x/y/width/height`**
（见 D16），读取一律走 `windows_ocr._rect()`。

表格走 `screen_command.table` 三段式：`geometry` 先把词并成单元格（避免把
"New York" 当成两列），`core` 再做局部区域与行列推断（一页多表、空白格、
同格换行），`render` 出三种格式。`action` 里旧的两条路径保留为兼容入口：
没有词框时按文本分隔符切，旧的 `parse_table_boxes()` 仍是公开函数。

## 线程模型

- Qt 主线程：所有 UI。
- OCR / 未来网络 action：`QThreadPool` / worker 线程，结果经 signal 回主线程。
  协作式 `cancel_token` 已接入；本地 OCR 不可强杀，取消语义为丢弃结果。
  每个任务带代数（`_job_gen`），取消或重入后迟到的旧结果会被丢弃。
- 热键：独立 Win32 线程（消息循环），触发后经 Qt Signal 桥（queued connection）回主线程。

## DPI 与多显示器

- 进程 per-monitor DPI aware（Qt6 默认）。
- 每个物理屏一个 OverlayWindow，窗口 geometry = 该屏 `QScreen.geometry()`
  （覆盖任务栏，避免漏出可点区域）；坐标换算按 `devicePixelRatio` 做逻辑像素 ↔ 物理像素。
- 选区统一以**全局逻辑坐标**表示，裁剪时换算到目标屏物理像素。
