# ScopeDesk

<p align="center"><img src="docs/icon.png" width="96" alt="ScopeDesk icon"></p>

[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-1679C5)](https://github.com/Blankus1226/ScopeDesk/releases/latest)
[![Release](https://img.shields.io/github/v/release/Blankus1226/ScopeDesk)](https://github.com/Blankus1226/ScopeDesk/releases)
[![Tests](https://github.com/Blankus1226/ScopeDesk/actions/workflows/tests.yml/badge.svg)](https://github.com/Blankus1226/ScopeDesk/actions/workflows/tests.yml)
[![MIT](https://img.shields.io/badge/license-MIT-008675)](LICENSE)

**[Download Windows x64 ZIP](https://github.com/Blankus1226/ScopeDesk/releases/latest/download/ScopeDesk-windows-x64.zip)** · [Changelog](CHANGELOG.md) · [简体中文](README.md)

Local Windows companion for the **SIGLENT SDS824X HD** oscilloscope: USB screen capture, parameter control, Chinese text/optional voice input, optional local or API-based LLM intent routing, experiment recording, and waveform export.

> **No model files are required by default.** The GUI, screenshots, parameter editor, deterministic rules, lab assistant, and waveform export work without any AI. Local models, OpenAI-compatible APIs, and speech-to-text are optional.
>
> Unofficial project. Not affiliated with or endorsed by SIGLENT. Windows only.
>
> Status: experimental; tested on Windows with a real SDS824X HD. Firmware, options, and instrument-mode coverage is not exhaustive.

Press **F7** to capture an experiment and **F4** to compare two records from the same channel. Export local Word, Excel and PDF reports with screenshots, conditions, notes, differences and relative errors. No Office installation or model is required. Qwen3 8B Q4_K_M is the reference local model for natural-language commands.

**F2** selects a device and transport. Only the default SDS824X HD over USB/WinUSB enables control. Other USBTMC or raw TCP configurations issue one `*IDN?` query and disconnect. See [device interface](docs/DEVICES.md).

## Preview

![Voice workflow](docs/images/voice.gif)

This UI recording replays SenseVoice transcripts from synthesized Chinese speech with simulated measurements and a previously captured waveform.

<p align="center"><img src="docs/images/main-window.png" width="900" alt="ScopeDesk main window"></p>

Real hardware capture; the device serial number is replaced with the model name.

## Highlights

- USBTMC over WinUSB/libusb; no NI-VISA required.
- 208 parameter definitions with Chinese names, unit conversion, range/enum validation, readback, and undo.
- Optional Chinese speech-to-text with SenseVoice + Silero VAD.
- Optional intent routing through a local `llama.cpp` server or any OpenAI Chat Completions-compatible endpoint.
- Closed action set: a model can only select an allowed operation name; it never produces SCPI directly.
- Pre-filters for negation, questions, multi-command input, and unrelated conversation; readback after writes; guarded undo.
- Experiment assistant: measurements, N-cycle display, trigger centering, records, compare-with-last, spoken readings, CSV/waveform export.

## Not included

Model weights (GGUF/ONNX), `llama.cpp` binaries, `.ai-env`, built EXEs, personal preferences, and device serial numbers are not part of this repository. See [docs/AI_SETUP.md](docs/AI_SETUP.md).

## Quick start

### Windows package

Download the Windows x64 package from [Releases](https://github.com/Blankus1226/ScopeDesk/releases).

> **Unsigned build warning:** The Windows package is not code-signed. On first launch after downloading it from GitHub, Windows SmartScreen may warn that Windows protected your PC or that the publisher is unknown. Confirm that the file comes from this repository's Releases, then click **More info → Run anyway**. If you prefer, run from source below or build it yourself.

Model files are not included in the package; speech and local models must be prepared separately as described in [docs/AI_SETUP.md](docs/AI_SETUP.md).

Requirements: Windows 10/11, Python 3.13, an SDS824X HD connected over USB DEVICE, and a WinUSB driver.

From the repository root:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe tools\check_env.py
.\.venv\Scripts\python.exe desk.py
```

Driver setup: [docs/WINUSB.md](docs/WINUSB.md).

Build:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\tools\build.ps1 -Python .\.venv\Scripts\python.exe
```

## AI modes

| Mode | Requirement |
| --- | --- |
| Local rules (default) | none |
| Local llama.cpp | user-provided llama.cpp + GGUF |
| OpenAI-compatible API | endpoint, model name, optional key |
| Transcription only | optional ASR models |

Voice requires a `.ai-env` environment plus SenseVoice and Silero VAD files. Without them, type commands in the input box. The UI and detailed documentation are in Chinese; see:

- [User guide](docs/USER_GUIDE.zh-CN.md)
- [AI, local models, and speech setup](docs/AI_SETUP.md)
- [WinUSB setup](docs/WINUSB.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Safety and privacy](docs/SAFETY.md)
- [Development and testing](docs/DEVELOPMENT.md)
- [Third-party notices](docs/THIRD_PARTY.md)
- [Chinese command reference](docs/VOICE_COMMANDS.zh-CN.md)

## Safety

- Models cannot execute arbitrary SCPI. Operations are validated against the parameter table and action set.
- Readback is checked after writes; undo verifies that a value has not been changed manually.
- Speech and models can be wrong about numbers, signs, units, and homophones. Verify important settings against the instrument.
- Not for safety-critical use. See [docs/SAFETY.md](docs/SAFETY.md).

## License

MIT. Maintained by [Blankus1226](https://github.com/Blankus1226) with AI-assisted development. Third-party dependencies and user-installed models follow their own licenses. See [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md). SIGLENT and SDS824X HD are trademarks of their respective owners.
