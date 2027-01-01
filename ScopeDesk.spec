# -*- mode: python ; coding: utf-8 -*-
from importlib.metadata import distribution
from PyInstaller.utils.hooks import collect_all, collect_data_files

datas = [('scope.ico', '.')] + collect_data_files('docx', includes=['templates/*'])
for name in ('python-docx', 'lxml', 'xlsxwriter', 'reportlab', 'charset-normalizer',
             'typing-extensions', 'Pillow', 'pyusb'):
    for file in distribution(name).files or ():
        if file.name.lower().startswith(('license', 'copying', 'notice')):
            datas.append((str(file.locate()), 'licenses/' + name))
binaries = []
hiddenimports = ['usb.backend.libusb1']
tmp_ret = collect_all('libusb_package')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['desk.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['numpy', 'matplotlib', 'scipy', 'pandas'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ScopeDesk',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['scope.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ScopeDesk',
)
