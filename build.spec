# -*- mode: python ; coding: utf-8 -*-
import os

block_cipher = None

UPX_EXCLUDE = [
    'api-ms-win-crt-*.dll',
    'api-ms-win-core-*.dll',
    'ucrtbase.dll',
    'vcruntime*.dll',
    'msvcp*.dll',
    'python3*.dll',
]

ALL_APPS = {"tasks_runner"}

# Read selected apps from environment variable set by wrapper script.
# Examples:
#   BUILD_APPS=all
#   BUILD_APPS=hex_viewer,merge_tool
_selected_raw = os.environ.get("BUILD_APPS", "all").strip().lower()

if _selected_raw == "all":
    SELECTED_APPS = ALL_APPS
else:
    SELECTED_APPS = {x.strip() for x in _selected_raw.split(",") if x.strip()}
    unknown = SELECTED_APPS - ALL_APPS
    if unknown:
        raise SystemExit(f"Unknown app(s) in BUILD_APPS: {', '.join(sorted(unknown))}")

# tasks_runner
if "tasks_runner" in SELECTED_APPS:
    a_tasks_runner = Analysis(
        ['tasks_runner.py'],
        pathex=[],
        binaries=[],
        datas=[('icons', 'icons')],
        hiddenimports=['wx', 'wx.stc'],
        hookspath=[],
        runtime_hooks=[],
        excludes=[],
        cipher=block_cipher,
    )

    pyz_tasks_runner = PYZ(a_tasks_runner.pure, a_tasks_runner.zipped_data, cipher=block_cipher)

    exe_tasks_runner = EXE(
        pyz_tasks_runner, a_tasks_runner.scripts, a_tasks_runner.binaries, a_tasks_runner.zipfiles, a_tasks_runner.datas, [],
        name='tasks_runner',
        debug=False, strip=False, upx=True, console=True,
        upx_exclude=UPX_EXCLUDE,
        runtime_tmpdir=None,
        icon='icons/tasks_runner.ico',
    )
