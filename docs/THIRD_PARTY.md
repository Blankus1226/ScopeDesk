# 第三方依赖与许可

本仓库自身的代码和文档按 [MIT License](../LICENSE) 提供。以下第三方组件不包含在
仓库中（或仅通过 `requirements*.txt` 在安装时获取），它们各自遵循上游许可。请在使用
和再分发前核对最新版本及许可证文本。

## Python 运行依赖

| 依赖 | 用途 | 上游许可 |
| --- | --- | --- |
| [Pillow](https://python-pillow.org/) | 屏幕 PNG 校验、图像显示 | MIT-CMU / HPND（上游声明） |
| [pyusb](https://github.com/pyusb/pyusb) | USB 访问 | BSD-3-Clause |
| [libusb-package](https://pypi.org/project/libusb-package/) | 打包 libusb 二进制 | Python 包装代码 Apache-2.0；内含的 libusb 按上游许可分发 |
| Tkinter（Python 标准库） | 桌面界面 | Python Software Foundation License |

## 实验报告

| 依赖 | 用途 | 上游许可 |
| --- | --- | --- |
| [python-docx](https://github.com/python-openxml/python-docx) | Word | MIT |
| [lxml](https://lxml.de/) | Word XML 处理 | BSD-3-Clause 及其依赖许可 |
| [XlsxWriter](https://github.com/jmcnamara/XlsxWriter) | Excel | BSD-2-Clause |
| [ReportLab](https://www.reportlab.com/) | PDF | BSD 类许可 |
| [charset-normalizer](https://github.com/jawah/charset_normalizer) | PDF 依赖 | MIT |

## 构建依赖

| 依赖 | 用途 | 上游许可 |
| --- | --- | --- |
| [PyInstaller](https://pyinstaller.org/) | 打包 Windows 可执行文件 | GPL-2.0-or-later，带 bootloader 例外 |

## 可选、由用户自行安装的组件

这些组件不随仓库分发；其模型权重和运行时受各自许可约束。

| 组件 | 用途 | 上游 |
| --- | --- | --- |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | 本机 GGUF 推理 | MIT（以 release 内 LICENSE 为准） |
| Qwen3 模型 / GGUF | 本机或 API 模型 | Qwen3 模型卡及 `LICENSE-Qwen3.txt` 等上游文件（常见为 Apache-2.0） |
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) | 本地语音识别运行时 | 以上游 LICENSE 为准 |
| [SenseVoice / FunASR](https://github.com/modelscope/FunASR) | 英文/中文/日文/韩文/粤语语音识别模型 | 按 FunASR/模型卡说明，模型文件遵循其上游许可 |
| [Silero VAD](https://github.com/snakers4/silero-vad) | 语音活动检测 | 以上游 LICENSE 为准 |
| Ollama / 其它 OpenAI 兼容服务 | 外部或本机模型服务 | 各自服务条款 |
| Windows System.Speech / PowerShell | 可选中文语音播报、驱动安装脚本 | 随 Windows 提供 |

## 品牌与文档

SIGLENT、SDS824X HD 等名称是各自权利人的商标。本项目为独立项目，不针对任何厂商
提供背书或认证。参数名称和 SCPI 命令来自公开的仪器编程接口及项目作者的经验；
`SDS824X_HD.md` 是本项目自己编写的模型系统说明，不包含厂商手册原文。

如果你再分发打包后的 EXE，请确保同时遵守 PyInstaller、Pillow、pyusb、libusb 以及
（如包含）模型和 llama.cpp 的许可要求；不要把无权再分发的模型打进仓库或发布包。
