#!/usr/bin/env python3
"""Check required runtime packages and optional local AI files."""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(os.environ.get('SCOPEDESK_HOME', Path(__file__).resolve().parent.parent))
ASR_DIR = Path(os.environ.get('SCOPEDESK_ASR_DIR', ROOT / 'local-ai'))
AI_DIR = Path(os.environ.get('SCOPEDESK_AI_DIR', ROOT / 'local-ai'))
LLAMA = Path(os.environ.get('SCOPEDESK_LLAMA_SERVER', AI_DIR / 'llama' / 'llama-server.exe'))
MODEL = os.environ.get('SCOPEDESK_LOCAL_MODEL', 'Qwen3-8B-Q4_K_M.gguf')
MODEL_PATH = Path(MODEL)
if not MODEL_PATH.is_absolute():
    MODEL_PATH = AI_DIR / MODEL_PATH


def mark(ok: bool) -> str:
    return 'OK  ' if ok else 'MISSING'


def main() -> int:
    print('ScopeDesk environment check')
    print('Python:', sys.version.split()[0], f'({sys.executable})')
    print('Project:', ROOT)
    print()

    required = [('Pillow', 'PIL'), ('pyusb', 'usb'), ('libusb-package', 'libusb_package'),
                ('python-docx', 'docx'), ('XlsxWriter', 'xlsxwriter'), ('ReportLab', 'reportlab')]
    missing = False
    print('Required runtime packages:')
    for name, module in required:
        ok = importlib.util.find_spec(module) is not None
        missing |= not ok
        print(f'  {mark(ok)} {name}')
    print()

    prompt = ROOT / 'SDS824X_HD.md'
    print('Prompt file:')
    print(f'  {mark(prompt.is_file())} {prompt}')
    print()

    print('Optional local llama.cpp mode:')
    print(f'  {mark(LLAMA.is_file())} server: {LLAMA}')
    print(f'  {mark(MODEL_PATH.is_file())} model : {MODEL_PATH}')
    print()

    print('Optional offline speech (SenseVoice + Silero):')
    asr_python = Path(os.environ.get('SCOPEDESK_ASR_PYTHON', ROOT / '.ai-env' / 'Scripts' / 'python.exe'))
    print(f'  {mark(asr_python.is_file())} python: {asr_python}')
    for name in ('model.int8.onnx', 'tokens.txt', 'silero_vad.onnx'):
        print(f'  {mark((ASR_DIR / name).is_file())} {ASR_DIR / name}')
    print()
    print('AI and voice features are optional. See docs/AI_SETUP.md.')
    return 1 if missing else 0


if __name__ == '__main__':
    raise SystemExit(main())
