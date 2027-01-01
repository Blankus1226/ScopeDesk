# local-ai（可选）

本目录不包含任何模型权重或二进制文件。模型和 llama.cpp 运行时由使用者自行准备，
且目录内容已被 `.gitignore` 排除，请不要把它们提交到 Git。

## 本机 llama.cpp 模式

默认布局：

```text
local-ai/
  llama/
    llama-server.exe
    ...同一次 llama.cpp 发布中的 DLL...
  Qwen3-8B-Q4_K_M.gguf
```

在「模型设置」选择「本机 · llama.cpp」。可用环境变量覆盖：

- `SCOPEDESK_AI_DIR`：模型与运行时根目录（默认 `local-ai/`）
- `SCOPEDESK_LLAMA_SERVER`：`llama-server.exe` 的完整路径
- `SCOPEDESK_LOCAL_MODEL`：GGUF 文件名或绝对路径（默认 `Qwen3-8B-Q4_K_M.gguf`）
- `SCOPEDESK_LOCAL_ALIAS`：传给 llama.cpp 的模型别名
- `SCOPEDESK_VULKAN_DEVICE`：例如 `Vulkan0`、`Vulkan1`、`none`/`cpu` 或 `auto`
- `SCOPEDESK_LLAMA_THREADS`：CPU 线程数（默认 4）

模型、llama.cpp 及其许可证由使用者自行确认。详细说明见
[`docs/AI_SETUP.md`](../docs/AI_SETUP.md)。

## 离线语音（SenseVoice + Silero VAD）

`SCOPEDESK_ASR_DIR`（默认也是本目录）需要：

```text
model.int8.onnx
tokens.txt
silero_vad.onnx
```

语音功能可选；没有这些文件时，仍可在输入框里输入文字指令。详细安装方法见
[`docs/AI_SETUP.md`](../docs/AI_SETUP.md)。
