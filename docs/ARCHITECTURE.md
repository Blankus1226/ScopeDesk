# 架构说明

ScopeDesk 是一个单进程 Windows 桌面程序（Tkinter），可选地启动两个子进程：

1. ASR 子进程（`transcribe.py`，需要用户自备 SenseVoice/Silero 模型）；
2. 本机 llama.cpp 子进程（`llama-server.exe`，需要用户自备 llama.cpp 与 GGUF）。

默认的本地规则模式不启动任何模型子进程。

## 总览

```text
Tkinter UI (main thread)
  desk.py                 主窗口、基本控制、截图、线程间队列
  speech_panel.py         转写、模型设置、上下文、个人口令入口
  instrument_view.py      完整参数控制 (F3)
  lab_view.py             实验助手窗口 (F4)
        │
        │ Queue（所有 USB 操作）
        ▼
USB worker thread
  desk.py:worker()
        │
        ▼
  scope.py                USBTMC over WinUSB/libusb
        │
        ▼
  SDS824X HD

指令路径：
  语音 → transcribe.py → speech_panel.transcript()
  文字 ────────────────────────┘
        │
        ▼
  scope_filter.screen()
        ├─ ignore / invalid ───────────────► 不执行
        ├─ direct → scope_voice / terms / instrument / lab / wave_data
        └─ model  → intent.Engine
                      ├─ 本机 llama.cpp（可选，grammar 约束）
                      ├─ OpenAI 兼容接口（可选）
                      └─ 本地规则模式下拒绝需要语义解析的句子

执行路径：
  scope_actions.Actions.perform() → USB worker → 回读 → 可撤回记录
```

## 模块职责

| 文件 | 职责 |
| --- | --- |
| `devices.py` | F2 识别与通信层注册，仅默认组合进入完整控制 |
| `reports.py` / `report_view.py` | 本地读取 F7 记录，在单独线程生成 Word、Excel 和 PDF |
| `desk.py` | 启动入口、主窗口、截图保存、单 USB worker 线程、自动刷新 |
| `scope.py` | libusb/WinUSB USBTMC 收发；`*IDN?` 校验；PNG 拼接与尺寸检查 |
| `instrument.py` | 208 项参数的 `Spec`、中文别名、单位/范围校验、读写命令生成 |
| `terms.py` | 中文数值/单位/通道解析与术语纠正 |
| `scope_voice.py` | 明确中文口令和参数串的本地解析；模型候选表生成 |
| `scope_filter.py` | 完整语句是否属于仪器请求的决策；否定、疑问、多指令保护 |
| `intent.py` | 封闭动作集；`Engine` 管理本机 llama.cpp / OpenAI 兼容接口 |
| `scope_actions.py` | 串行执行、回读、撤回栈、参数写入后校验 |
| `lab.py` / `lab_view.py` | 波形分析、周期显示、触发居中、实验记录、播报 |
| `wave_data.py` | 单块波形数据读取、抽取、CSV/二进制导出 |
| `speech_panel.py` | 语音状态机、模型设置、上下文、ASR 子进程、帮助文档 |
| `transcribe.py` | 可选的 SenseVoice + Silero VAD 子进程；不保存音频 |
| `instrument_view.py` | F3 完整参数浏览、搜索、读值、手动单条 SCPI 输入 |
| `personal.py` | 个人口令的本地保存、校验与窗口 |
| `SDS824X_HD.md` | 给模型的中文系统说明（可作为普通文本修改） |
| `tests/` | 无需硬件的 unittest 回归测试 |

## 线程模型

- **排队与取消** 使用 Future 区分待执行和已开始。Esc 只取消尚未开始的助手指令，开始后由仪器工作线程完成读写与回读。

- **主线程**只负责 Tkinter 绘制和事件。
- **USB worker** 是 `desk.worker()`，所有收发都经过同一个 `queue.Queue`；UI 不直接
  访问 `Scope`。这样避免多个线程争用 USBTMC 接口。
- **模型推理线程**在 `speech_panel.Assistant.work()`，使用 `self.jobs` 队列。
  请求带有 generation 编号，过期结果会被丢弃。
- **ASR 子进程**使用 stdin/stdout 文本协议，`-I` 隔离环境，退出时关闭或终止。
- **llama.cpp** 只监听 `127.0.0.1` 的随机端口，并带每次启动生成的 API key。

## 安全不变量

1. 模型只输出动作标签，不输出 SCPI；见 `intent.py` 的 `ACTIONS`、`MODELS` 和
   `infer()`。
2. OpenAI 兼容接口的响应也只按动作名映射，且要经过候选名称校验。
3. 写入前按参数表校验键和值；写入后按回读比较。
4. 撤回前先确认当前回读值没有被手动改动，否则拒绝覆盖。
5. 本地规则模式和只转写模式都不调用模型。

更多细节见 [SAFETY.md](SAFETY.md)。

## 可选 AI 与文件位置

源码运行时，根目录是仓库根目录；打包运行时，优先使用 EXE 同目录（如果那里有
`SDS824X_HD.md`），否则兼容旧的两级上级目录布局。`SCOPEDESK_HOME` 可显式指定根目录。

| 内容 | 默认位置 | 环境变量 |
| --- | --- | --- |
| 系统说明 | `<根目录>/SDS824X_HD.md` | — |
| 偏好设置/个人口令 | `<根目录>/speech-settings.json`、`个人口令.json` | `SCOPEDESK_HOME` |
| ASR 脚本 | `<根目录>/transcribe.py` | — |
| ASR 环境 | `<根目录>/.ai-env` | `SCOPEDESK_ASR_PYTHON` |
| ASR 模型 | `<根目录>/local-ai` | `SCOPEDESK_ASR_DIR` |
| 本机 LLM 运行时/模型 | `<根目录>/local-ai` | `SCOPEDESK_AI_DIR` 等 |

打包时由 `tools/build.ps1` 把 `SDS824X_HD.md` 和 `transcribe.py` 复制到输出目录。
`.ai-env`、模型和 llama.cpp 文件需要用户自行放到 EXE 同目录（或通过环境变量指定）。

## 测试

`tests/` 使用假示波器、假 HTTP 端点和模拟 UI 对象，不依赖真机或模型。测试覆盖：

- 中文术语、参数解析和否定/多指令过滤；
- 模型输出校验（拒绝 SCPI、哈希/候选不匹配等）；
- 参数表全量读写命令生成与撤回；
- 实验助手、波形块校验；
- 本地规则模式下不启动模型。

运行方式见 [DEVELOPMENT.md](DEVELOPMENT.md)。

## 有意不做的事

- 不执行模型生成的任意 SCPI；
- 不开放删除、校准、固件修改、整机复位、外部信号输出等操作；
- 不发送音频、屏幕截图或仪器序列号给模型接口；
- 不随仓库分发模型或二进制运行时。
