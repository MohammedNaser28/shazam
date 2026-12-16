# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Sonar ID (--onedir windowed bundle with assets, schema, and ffmpeg)."""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(SPECPATH)

datas = [
    (os.path.join(ROOT, "assets"), "assets"),
    (os.path.join(ROOT, "logic", "database", "schema.sql"), os.path.join("logic", "database")),
]

ffmpeg_name = "ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg"
ffmpeg_path = os.path.join(SPECPATH, "bin", ffmpeg_name)
binaries = [(ffmpeg_path, "bin")] if os.path.isfile(ffmpeg_path) else []

icon_path = os.path.join(
    SPECPATH,
    "sonar_id.ico" if sys.platform.startswith("win") else "sonar_id.png",
)
icon = icon_path if os.path.isfile(icon_path) else None

hiddenimports = [
    "gui",
    "gui.app",
    "gui.models",
    "gui.theme",
    "gui.backend",
    "gui.backend.base",
    "gui.backend.logic_adapter",
    "gui.backend.mock",
    "gui.ui",
    "gui.ui.main_window",
    "gui.ui.identify_page",
    "gui.ui.library_page",
    "gui.ui.evaluation_page",
    "gui.ui.settings_dialog",
    "gui.ui.top_bar",
    "gui.ui.widgets",
    "gui.ui.widgets.waveform",
    "gui.ui.widgets.spectrogram",
    "gui.ui.widgets.thin_bar",
    "gui.ui.widgets.stat_block",
    "logic.audio",
    "logic.audio.loader",
    "logic.audio.preprocessing",
    "logic.database",
    "logic.database.database",
    "logic.database.index",
    "logic.database.storage",
    "logic.database.transfer",
    "logic.dsp",
    "logic.fingerprint",
    "logic.fingerprint.extractor",
    "logic.fingerprint.generator",
    "logic.fingerprint.types",
    "logic.recognition",
    "logic.recognition._deps",
    "logic.recognition.bridge",
    "logic.recognition.identify",
    "logic.recognition.matcher",
    "logic.recognition.pipeline",
    "PySide6.QtSvg",
]

a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SonarID",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=icon,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="SonarID",
)
