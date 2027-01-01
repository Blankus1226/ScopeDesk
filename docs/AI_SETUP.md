# AI、本地模型与离线语音配置

ScopeDesk 默认使用**本地规则**，不需要任何额外文件。本文说明如何按需启用以下可选项：

1. 通过 OpenAI 兼容接口接入本机或远程模型；
2. 使用本机 llama.cpp 直接运行 GGUF 模型；
3. 安装 SenseVoice + Silero VAD 进行离线语音转写。

仓库不包含模型权重、llama.cpp 二进制或 ASR 模型。`local-ai/` 与 `.ai-env/` 均已加入
`.gitignore`，请不要把这些文件提交到 Git。

## 模式一览

| 模式 | 位置 | 需要 |
| --- | --- | --- |
| 本地规则（默认） | 模型设置 → 本地规则 | 无 |
| OpenAI 兼容接口 | 模型设置 → OpenAI 兼容接口 | 服务地址、模型名、可选 API 密钥 |
| 本机 · llama.cpp | 模型设置 → 本机 · llama.cpp | llama.cpp + GGUF 文件 |
| 只转写 | 模型设置 → 只转写 | ASR 环境即可，不需要 LLM |
| 开启转写 F9 | 主界面按钮 | ASR 环境 + SenseVoice + Silero VAD |

> 本地规则的可用范围包括：截图、采集控制、通道、时基、触发、测量、实验助手和
> 语音口令表中列出的明确参数。需要同义表达或上下文指代的句子会选择模型路径；
> 在本地规则模式下，这类句子只会提示配置模型，不执行操作。

## 方案一：OpenAI 兼容接口

打开「模型设置」，选择 **OpenAI 兼容接口**，填写：

- 接口地址：例如 `http://127.0.0.1:11434/v1` 或 `http://127.0.0.1:8080/v1`；
- 模型名称：服务端实际的模型名；
- API 密钥：仅当服务端需要时填写。

接口会调用 `<地址>/chat/completions`；如果地址已经以 `/chat/completions` 结尾，则直接使用。

### Ollama 示例

```powershell
ollama serve
ollama pull qwen3:8b
```

| 字段 | 值 |
| --- | --- |
| 接口地址 | `http://127.0.0.1:11434/v1` |
| 模型名称 | `qwen3:8b` |
| API 密钥 | 留空或按服务端要求填写 |

### llama.cpp server 示例

```powershell
.\llama-server.exe -m .\Qwen3-8B-Q4_K_M.gguf --alias qwen3-8b `
  --host 127.0.0.1 --port 8080 -c 3072
```

| 字段 | 值 |
| --- | --- |
| 接口地址 | `http://127.0.0.1:8080/v1` |
| 模型名称 | `qwen3-8b` |
| API 密钥 | 如果服务启动时设置了 API key，则填写对应密钥 |

### 安全与限制

- 非本机地址必须使用 `https://`；`http://` 只允许 `127.0.0.1`、`localhost`、`::1`。
- 接口地址、模型名和密钥**不会写入磁盘**。应用设置后，`speech-settings.json` 只记录
  「只转写」，下次启动需要重新选择接口并填写。API 密钥只保留在本次进程内存中。
- 外部接口收到的是系统说明、待解析文字、必要的候选名称以及你选择保留的上下文；
  不会发送音频、屏幕截图或仪器序列号。
- 模型必须返回封闭动作集中的一个动作名（或「无操作」）。返回任意 SCPI、脚本或
  表外名称都会被拒绝。接口模式没有本机模式的 grammar 约束，但仍会做本地候选校验。
- 如果使用云端服务，请按服务商的隐私政策评估数据留存。

## 方案二：本机 llama.cpp（可选）

这条路径让程序自己启动本机 `llama-server.exe`，并给模型输出施加 grammar 约束，
只允许它选择封闭动作名。它比 OpenAI 兼容接口多一层语法保证，但需要自行准备
运行时和模型文件。

### 需要准备

1. 从 [llama.cpp 发布页](https://github.com/ggml-org/llama.cpp/releases) 下载
   Windows 版本（测试环境使用过 `llama-b13852.zip`），解压出 `llama-server.exe`、
   相关 DLL 和依赖文件；
2. 准备一个 GGUF 模型。测试环境使用 `Qwen3-8B-Q4_K_M.gguf`（8B，约 5 GB，Qwen3
   模型许可见上游仓库）；也可以使用其它兼容的 GGUF，并相应地修改模型名；
3. 期望的目录结构：

```text
local-ai/
  llama/
    llama-server.exe
    ...同一次 llama.cpp 发布中的文件和 DLL...
  Qwen3-8B-Q4_K_M.gguf
```

在「模型设置」选择 **本机 · llama.cpp**。程序会：

- 用 `llama-server.exe --list-devices` 查找 Vulkan 设备；
- 在 `127.0.0.1` 上绑定随机端口启动服务；
- 为每次启动生成随机的本机 API 密钥；
- 使用 `SDS824X_HD.md` 作为系统说明，并把模型输出约束在动作名集合内；
- 切换模型或退出程序时关闭本地服务。

### 环境变量

这些变量在进程启动时读取；修改后需要重启程序。

| 变量 | 作用 | 默认值 |
| --- | --- | --- |
| `SCOPEDESK_HOME` | 提示词、偏好设置、可选本地资源的根目录 | 源码目录；打包后优先 EXE 同目录 |
| `SCOPEDESK_AI_DIR` | llama.cpp 与 GGUF 所在目录 | `local-ai/` |
| `SCOPEDESK_LLAMA_SERVER` | `llama-server.exe` 完整路径 | `local-ai/llama/llama-server.exe` |
| `SCOPEDESK_LOCAL_MODEL` | GGUF 文件名或绝对路径 | `Qwen3-8B-Q4_K_M.gguf` |
| `SCOPEDESK_LOCAL_ALIAS` | 传给 llama.cpp 的模型别名 | `Qwen3-8B` |
| `SCOPEDESK_VULKAN_DEVICE` | 例如 `Vulkan0`、`Vulkan1`、`none`/`cpu` 或 `auto` | 优先使用 NVIDIA/AMD 等独立显卡；否则使用第一个 Vulkan 设备；没有 Vulkan 时用 CPU |
| `SCOPEDESK_LLAMA_THREADS` | CPU 线程数 | `4` |

### 排查

- **未找到本地 llama.cpp 服务 / 模型文件**：检查上面的路径；也可以改用 OpenAI
  兼容接口，配合 Ollama 或本机 `llama-server.exe`。
- **没有 Vulkan 设备**：安装显卡驱动，或设置 `SCOPEDESK_VULKAN_DEVICE=none` 在 CPU
  上运行；8B 模型在 CPU 上会明显变慢。
- **显存不足或加载失败**：换更小的量化/模型，降低上下文窗口，或关闭其它占用显存的程序。
- **启动失败**：确认 `llama-server.exe` 与 DLL 来自同一次发布，并且不要手动移动其中
  单个文件。

## 方案三：离线语音（SenseVoice + Silero VAD）

语音不是必需功能。未配置模型时，仍然可以直接在输入框里输入文字指令；按 F9 会得到
可读的提示。在没有模型的机器上，建议直接使用文字输入和参数面板。

### 安装转写环境

推荐 Python 3.13，与开发环境一致：

```powershell
.\tools\setup_asr.ps1
```

或手动执行：

```powershell
py -3.13 -m venv .ai-env
.\.ai-env\Scripts\python.exe -m pip install -r requirements-asr.txt
```

`tools\setup_asr.ps1` 只安装依赖并检查模型文件，不会下载模型，也不会修改驱动。
脚本会优先使用 `py -3.13` 创建 `.ai-env`；如果 Python 3.13 不在 PATH 中，可用
`-Python` 指定可执行文件路径。

### 准备模型文件

将下面三个文件放入 `local-ai/`（或 `SCOPEDESK_ASR_DIR` 指向的目录）：

```text
model.int8.onnx
tokens.txt
silero_vad.onnx
```

- `model.int8.onnx` 与 `tokens.txt`：来自 [sherpa-onnx 的模型发布](https://github.com/k2-fsa/sherpa-onnx/releases)
  中的 SenseVoice 中文/英文/日文/韩文/粤语模型包（文件名和压缩包名可能随版本变化，
  解压后确认是这两个文件名即可）；
- `silero_vad.onnx`：同在 [sherpa-onnx releases](https://github.com/k2-fsa/sherpa-onnx/releases)
  的 ASR 模型发布中获取；
- 确认模型的许可条款；仓库**不重新分发**这些模型，请从上游获取。
- 如果使用其它模型文件名，可在 `transcribe.py` 中调整，或按你自己的方式修改目录。

### 运行

按 **F9**，等待顶部出现「聆听中」后说话；完整语句会在停顿后送入解析。支持的可说
口令见 [VOICE_COMMANDS.zh-CN.md](VOICE_COMMANDS.zh-CN.md)。没有麦克风权限或模型
文件时，界面会提示原因。

可选环境变量：

| 变量 | 作用 | 默认值 |
| --- | --- | --- |
| `SCOPEDESK_ASR_PYTHON` | 装有 `requirements-asr.txt` 依赖的 Python 可执行文件 | `.ai-env\Scripts\python.exe`；源码运行时若不存在则尝试当前 Python |
| `SCOPEDESK_ASR_DIR` | 存放 `model.int8.onnx`、`tokens.txt`、`silero_vad.onnx` 的目录 | `local-ai/` |

程序会把麦克风音频留在本机内存中处理，不把音频写入磁盘。离线语音只负责转写；
是否把文字交给模型、交给哪个模型，由「模型设置」决定。

「播报读数」使用 Windows 自带的中文语音合成（System.Speech），不需要额外模型；
如果系统未安装中文语音包，该功能可能不可用。播报期间听写会暂停。

## 检查环境

```powershell
.\.venv\Scripts\python.exe tools\check_env.py
```

脚本会列出必需 Python 包、提示词文件，以及可选的 llama.cpp、模型文件和 ASR 文件
是否就绪。缺少可选 AI/语音文件不会阻止主程序运行。

## 隐私与安全边界

- 默认模式不调用模型，也不联网。
- 本机模型只在本机回环地址上监听；API 模式由你决定把文字发送到哪个服务。
- 模型只负责**选择动作名**，不直接生成 SCPI；最终命令还会经过参数表、前置过滤、
  候选校验和仪器回读。
- 语音识别可能有同音字、小数点、负号和单位错误；重要设置请以回读值为准。
- 不要把 API 密钥、GGUF/ONNX 模型或 `.ai-env` 提交到仓库。

相关文档：[架构说明](ARCHITECTURE.md)、[安全边界](SAFETY.md)、[第三方依赖](THIRD_PARTY.md)。
