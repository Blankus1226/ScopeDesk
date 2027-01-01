# ScopeDesk

<p align="center"><img src="docs/icon.png" width="96" alt="ScopeDesk icon"></p>

[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-1679C5)](https://github.com/Blankus1226/ScopeDesk/releases/latest)
[![Release](https://img.shields.io/github/v/release/Blankus1226/ScopeDesk)](https://github.com/Blankus1226/ScopeDesk/releases)
[![Tests](https://github.com/Blankus1226/ScopeDesk/actions/workflows/tests.yml/badge.svg)](https://github.com/Blankus1226/ScopeDesk/actions/workflows/tests.yml)
[![MIT](https://img.shields.io/badge/license-MIT-008675)](LICENSE)

**[下载 Windows x64 便携版](https://github.com/Blankus1226/ScopeDesk/releases/latest/download/ScopeDesk-windows-x64.zip)**　·　[首次连接](docs/WINUSB.md)　·　[实验报告](docs/REPORTS.md)　·　[版本记录](CHANGELOG.md)　·　[English](README.en.md)

一个面向 **SIGLENT SDS824X HD** 的 Windows 本地示波器助手：通过 USB 回读仪器屏幕、控制常用参数、执行中文指令，并提供可选的离线语音、本地大模型或 OpenAI 兼容接口。

按 **F7** 留下原屏和测量数据，按 **F4** 选两组记录生成 Word、Excel 或 PDF 报告。双手都在扶探头时，也可以说“分析波形”“记录这一组”“打开实验报告”。

<p align="center"><img src="docs/images/voice.gif" width="860" alt="语音分析、保存实验记录和导出报告"></p>

演示使用本机 SenseVoice 对合成中文语音的转写结果，回放在实际桌面界面中。仪器响应和读数为模拟数据，波形来自下方公开截图。

> **默认不需要任何模型文件。** 不配置 AI 时，界面、截图、参数面板、规则命令、实验记录和波形导出都可以正常使用；本地模型、云端/本机 API 和语音转写都是可选项。
>
> 非 SIGLENT 官方项目，与 SIGLENT 无关联。仅在 Windows 上验证。
>
> 状态：实验性项目，已在 Windows + SDS824X HD 实机使用；不同固件、选件和仪器模式下的支持范围未穷举。

## 界面预览

<p align="center"><img src="docs/images/main-window.png" width="900" alt="ScopeDesk 主界面"></p>

真机界面；截图中的设备序列号已替换为型号。

## 设备兼容性

| 型号 | 通信层 | 支持范围 | 验证情况 |
| --- | --- | --- | --- |
| SIGLENT SDS824X HD | USB DEVICE · WinUSB | 默认完整控制、回读、截图与实验记录 | 既有实机使用记录，未记录固件版本。v0.2.0 使用模拟仪器回归 |
| 自定义型号 | USBTMC · WinUSB | 仅查询型号 | 模拟测试 |
| 任意支持原始 SCPI 的型号 | TCP | 仅查询型号 | 模拟测试 |

按 **F2** 选择型号和通信层。其他型号的控制协议由开发者自行适配，见 [设备识别接口](docs/DEVICES.md)。本地模型以 **Qwen3 8B Q4_K_M + llama.cpp** 为验证基准。识别、记录和报告计算均可离线完成。

## 功能概览

- **仪器屏幕与控制**：USBTMC（WinUSB/libusb）连接，无需 NI-VISA；运行/停止/单次、水平时基、四个模拟通道、边沿触发等。
- **208 项参数语义表**（177 项可设、31 项只读）：中文参数名、单位换算、范围与枚举校验、回读显示，以及完整控制窗口（F3）。
- **可选中文语音**：SenseVoice 本地转写 + Silero VAD，按完整语句触发指令；没有语音模型时也可以直接输入文字。
- **可选 AI 意图解析**：默认仅用本地规则；也可以选择本机 `llama.cpp` 或任意 OpenAI Chat Completions 兼容接口。模型只负责从**封闭动作集**中选择操作名，不能生成任意 SCPI。
- **安全设计**：前置否定/疑问/多指令过滤、模型输出校验、写入后回读、撤回前检查当前值；自动设置等操作需要确认。
- **实验助手（F4）**：分析频率/周期/峰峰值/有效值等、显示 N 个周期、触发居中、记录一组、对比上次、播报读数、导出波形 CSV。
- **隐私优先**：默认不调用模型；离线语音不把音频写入磁盘；配置模型接口时不发送音频、屏幕和仪器序列号。

## 仓库不包含的内容

为了避免仓库体积过大并尊重第三方许可，下面这些内容**不在仓库中**：

- Qwen 等 GGUF 模型权重；
- llama.cpp 的 `llama-server.exe` 和 DLL；
- SenseVoice / Silero VAD 的 ONNX 模型；
- `.ai-env` 虚拟环境和打包后的 EXE；
- 个人口令、个人截图文件、本机 USB 设备序列号。

本地模型、ASR 模型和 API 的配置方法见 [docs/AI_SETUP.md](docs/AI_SETUP.md)。

## 快速开始

### Windows 打包版

可以从 [Releases](https://github.com/Blankus1226/ScopeDesk/releases) 下载 Windows x64 打包版。

> **未签名提示：** Windows 包没有进行代码签名。首次从 GitHub 下载并运行时，Windows SmartScreen 可能提示“Windows 已保护你的电脑”或“未知发布者”。请确认文件来自本仓库的 Releases，然后点击 **更多信息 → 仍要运行**。如果不放心，请使用下面的源码方式运行，或自行构建。

模型文件不包含在打包版中；语音和本地模型仍需按 [docs/AI_SETUP.md](docs/AI_SETUP.md) 自行准备。

### 环境

- Windows 10/11 64 位；
- Python 3.13（开发与测试环境；其它版本未验证）；
- SDS824X HD，通过 USB **DEVICE** 口连接；
- 首次使用需要安装 WinUSB 驱动：见 [docs/WINUSB.md](docs/WINUSB.md)。

### 运行源码

将仓库下载或克隆到本地后，在仓库根目录执行：

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe tools\check_env.py
.\.venv\Scripts\python.exe desk.py
```

程序启动后会尝试连接示波器；未连接时不会自动修改仪器设置。

### 打包 EXE

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\tools\build.ps1 -Python .\.venv\Scripts\python.exe
```

生成的 `dist\ScopeDesk\ScopeDesk.exe` 旁边会放入 `SDS824X_HD.md` 和 `transcribe.py`。可选的 `local-ai\`、`.ai-env\` 也放在 EXE 同目录即可。

## AI 与语音怎么选

| 模式 | 需要什么 | 说明 |
| --- | --- | --- |
| **本地规则（默认）** | 无 | 不调用模型。截图、参数面板、测量、实验助手和明确口令可用；需要语义理解的句子会提示配置模型 |
| **本机 · llama.cpp** | 自备 llama.cpp 和 GGUF | 完全本地，模型输出带 grammar 约束，只能选择封闭动作名 |
| **OpenAI 兼容接口** | 地址、模型名、密钥 | 可接本机 Ollama / llama.cpp server，也可接云端兼容服务；非本机地址要求 HTTPS |
| **只转写** | ASR 环境与模型 | 只显示转写文字，不解析、不执行 |
| **开启转写（F9）** | `.ai-env` + SenseVoice + Silero VAD | 语音可选；没有语音模型时，直接在输入框打字即可 |

模型设置中的接口地址、模型名和密钥不会写入磁盘；重启后需要重新填写。详细说明见 [docs/AI_SETUP.md](docs/AI_SETUP.md)。

## 开发路线

- [x] 中文指令、离线转写和可撤回控制
- [x] 设备识别接口与 Word、Excel、PDF 实验报告
- [ ] 收集不同固件的回读差异，补充实机兼容性记录
- [ ] 按社区提供的协议和测试结果评估独立设备适配器

欢迎通过 [Issue](https://github.com/Blankus1226/ScopeDesk/issues/new/choose) 提交可复现问题和设备适配建议。

## 使用与开发文档

- [用户指南](docs/USER_GUIDE.zh-CN.md)
- [AI、本地模型与离线语音配置](docs/AI_SETUP.md)
- [WinUSB 驱动安装与注意事项](docs/WINUSB.md)
- [架构说明](docs/ARCHITECTURE.md)
- [安全边界与隐私说明](docs/SAFETY.md)
- [开发、测试与扩展](docs/DEVELOPMENT.md)
- [第三方依赖与许可](docs/THIRD_PARTY.md)
- [语音口令表](docs/VOICE_COMMANDS.zh-CN.md)
- [贡献指南](CONTRIBUTING.md)

## 安全与隐私摘要

- 模型输出**永远不能**直接作为 SCPI 执行；只接受参数表内的操作。
- 语音/文本指令先经过本地过滤；否定、疑问、多指令和明显闲聊会被忽略。
- 自动设置、语义不确定的操作需要确认；设置完成后回读实际值，可在本次连接中撤回最近 16 项修改。
- 离线语音在本机完成，不保存录音；使用 OpenAI 兼容接口时只发送指令文字、必要的系统说明和用户选择开启的上下文。
- 撤回只能恢复参数和采集模式，不能找回已被覆盖的波形；自动设置会清空本次连接的操作记录。
- 本工具**不适用于安全关键用途**；测量结果和仪器设置务必按示波器面板回读与实验规范核对。

## 许可

项目由 [Blankus1226](https://github.com/Blankus1226) 维护，开发过程中使用了 AI 辅助编程。代码采用 [MIT License](LICENSE)。第三方依赖和用户自行安装的模型、运行时遵循各自许可，详见 [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md)。

SIGLENT、SDS824X HD 等名称是各自权利人的商标；本项目为独立项目，未获得 SIGLENT 的赞助或背书。
