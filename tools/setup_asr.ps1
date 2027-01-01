param(
    [string]$Python = ''
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

if (-not (Test-Path 'requirements-asr.txt')) {
    throw '请在 ScopeDesk 仓库根目录运行此脚本。'
}
$venv = Join-Path $root '.ai-env'
$pythonExe = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $pythonExe)) {
    Write-Host "创建 ASR 虚拟环境到 $venv ..."
    $pythonArgs = @()
    if (-not $Python) {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            $Python = 'py'
            $pythonArgs = @('-3.13')
        } else {
            $Python = 'python'
        }
    }
    & $Python @pythonArgs -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw '创建 .ai-env 失败，请检查 Python 3.13 是否可用。' }
}
Write-Host '安装离线语音依赖 ...'
& $pythonExe -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'pip 升级失败。' }
& $pythonExe -m pip install -r 'requirements-asr.txt'
if ($LASTEXITCODE -ne 0) { throw '安装 requirements-asr.txt 失败。' }

$modelDir = Join-Path $root 'local-ai'
Write-Host ''
Write-Host "ASR Python: $pythonExe"
$required = @('model.int8.onnx', 'tokens.txt', 'silero_vad.onnx')
$missing = @()
foreach ($name in $required) {
    if (-not (Test-Path (Join-Path $modelDir $name))) { $missing += $name }
}
if ($missing.Count -gt 0) {
    Write-Host '还缺少离线语音模型（仓库不包含这些文件）：'
    $missing | ForEach-Object { Write-Host "  local-ai\$_" }
    Write-Host '请按 docs/AI_SETUP.md 的说明下载 SenseVoice int8 与 Silero VAD，放入 local-ai\。'
} else {
    Write-Host '离线语音模型文件已齐备。按 F9 即可尝试开启转写。'
}
