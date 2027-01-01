# 开发、测试与扩展

## 环境

- Windows 10/11 64 位；
- Python 3.13（开发环境）；
- 运行依赖见 `requirements.txt`；打包依赖见 `requirements-dev.txt`；
- 可选 ASR 依赖见 `requirements-asr.txt`，建议单独安装到 `.ai-env`。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe tools\check_env.py
.\.venv\Scripts\python.exe desk.py
```

不需要模型或示波器即可启动窗口；没有设备时界面会显示未连接。硬件相关流程需要
SDS824X HD 实机验证。

## 测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t . -v
```

测试使用：

- `tests/test_commands.py`：术语、参数、撤回、错误处理；
- `tests/test_filter.py`：前置过滤、上下文、只转写、本地规则模式；
- `tests/test_instrument.py`：参数表全量生成、模型输出校验、撤回；
- `tests/test_ai.py`：假 HTTP 端点、关闭态、候选校验、拒绝任意 SCPI；
- `tests/test_lab.py`：实验助手、波形块、记录与撤回。

测试不调用真实模型或真实 USB；模型推理相关路径通过 patch 和假服务验证。新增参数或
口令时，建议同时补充对应的回归用例。

仓库的 GitHub Actions 工作流会在 `windows-latest` 上安装 `requirements.txt` 并运行
同一套测试。

## 打包

```powershell
.\tools\build.ps1 -Python .\.venv\Scripts\python.exe
```

脚本使用 `ScopeDesk.spec` 构建到 `dist\ScopeDesk\`，并把 `SDS824X_HD.md` 和
`transcribe.py` 放到 EXE 同目录。可选的 `local-ai\` 与 `.ai-env\` 由使用者自行放到
EXE 同目录；打包脚本不会复制模型文件。

构建后的程序优先在 EXE 同目录寻找 `SDS824X_HD.md`，以兼容旧的两级上级目录布局。
详细信息见 [ARCHITECTURE.md](ARCHITECTURE.md)。

## 新版自检

- [设备识别与适配](DEVICES.md) 和 [本地报告](REPORTS.md) 分别由 F2 和 F4 打开。
- `tests/test_regressions.py` 覆盖单位、参数范围、排队取消、自动设置、连续调档。另有 `tests/test_reports.py` 和 `tests/test_devices.py`。
- `python desk.py --self-test` 或 `ScopeDesk.exe --self-test` 在临时目录生成三种报告并检查 libusb 后端。不会连接仪器。Windows GUI 程序可用 `Start-Process .\ScopeDesk.exe -ArgumentList '--self-test' -Wait -PassThru` 查看退出码，0 表示通过。

## 添加参数

1. 在 `instrument.py` 的对应分组中增加 `add(...)` 或 `num(...)`；
2. 确认范围、单位、枚举值和读写命令与仪器编程手册一致；
3. 运行 `tests/test_instrument.py`，`test_all_controls` 会自动遍历所有参数并验证
   「查询」「设为」两种中文表达；
4. 在实机上验证回读和撤回。只开放参数表中明确列出的命令。

## 添加口令

- 明确口令和参数示例：`scope_voice.py` / `terms.py`；
- 指令是否进入仪器请求的过滤：`scope_filter.py`；
- 模型候选表与封闭动作名：`intent.py`；
- 实验助手流程：`lab.py`；
- 语音显示和模型设置：`speech_panel.py`。

模型永远不能直接执行 SCPI；不要新增允许任意字符串命令的路径。

## AI 与语音扩展

- OpenAI 兼容接口：`intent.Engine`；请求为单次、无状态，历史由调用方显式传入。
- 本机 llama.cpp：`intent.Engine.start()`；可以通过环境变量覆盖运行时和模型路径。
- 离线 ASR：`transcribe.py` 与 `speech_panel.Mic`；模型文件不会随仓库分发。
- 本地规则的候选检查：`intent.candidates()`、`scope_filter.screen()`。

具体 API 和模型配置见 [AI_SETUP.md](AI_SETUP.md)。

## 代码约定

- 保持现有风格：模块职责清晰、尽量少依赖、UI 逻辑与 USB/模型逻辑分离。
- 所有仪器读写都必须经过 `desk.worker()` 的队列，不要在 UI 线程直接调用 `Scope`。
- 新功能不得把模型输出直接拼接成 SCPI；新命令必须经过 `instrument.py` 或
  `scope_actions.py` 的参数与范围校验。
- 新增用户可见功能时更新对应的中文指南和用户文档。
- 不要提交 `.ai-env/`、模型、DLL、EXE、个人偏好、个人口令、设备序列号或 API 密钥。
- 修改 `ScopeDriver` / WinUSB 相关脚本时请特别谨慎，并说明需要管理员权限。
