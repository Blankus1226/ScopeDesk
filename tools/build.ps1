param(
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root

& $Python -m PyInstaller --noconfirm --distpath dist ScopeDesk.spec
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed.' }

$out = Join-Path $root 'dist\ScopeDesk'
Copy-Item -LiteralPath 'SDS824X_HD.md' -Destination $out -Force
Copy-Item -LiteralPath 'transcribe.py' -Destination $out -Force
Copy-Item -LiteralPath 'scope.ico' -Destination $out -Force
Copy-Item -LiteralPath 'README.md','README.en.md','LICENSE','CONTRIBUTING.md' -Destination $out -Force
Copy-Item -LiteralPath 'docs' -Destination $out -Recurse -Force
New-Item -ItemType Directory -Force -Path (Join-Path $out 'local-ai') | Out-Null
Copy-Item -LiteralPath 'local-ai\README.md' -Destination (Join-Path $out 'local-ai') -Force
$tools = Join-Path $out 'tools'
New-Item -ItemType Directory -Force -Path $tools | Out-Null
Copy-Item -LiteralPath 'tools\install_winusb.ps1','tools\WinUsbInstaller.cs','tools\setup_asr.ps1','tools\check_env.py' -Destination $tools
Copy-Item -LiteralPath 'requirements-asr.txt','CHANGELOG.md' -Destination $out
Write-Host ''
Write-Host "Built: $out\ScopeDesk.exe"
Write-Host 'Optional local AI belongs next to ScopeDesk.exe:'
Write-Host '  local-ai\ , .ai-env\ , and (for speech) transcribe.py'
Write-Host 'The application can also use an OpenAI-compatible API without any local model files.'
