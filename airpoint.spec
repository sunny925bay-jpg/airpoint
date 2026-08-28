# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for AirPoint
# Run:  pyinstaller airpoint.spec --noconfirm --clean

block_cipher = None

a = Analysis(
    ["airpoint/__main__.py"],
    pathex=["."],
    binaries=[],
    datas=[
        # Model and UI assets — mirrored under airpoint/ inside _MEIPASS
        ("airpoint/models/hand_landmarker.task", "airpoint/models"),
        ("airpoint/ui/theme.qss",               "airpoint/ui"),
    ],
    hiddenimports=[
        # pynput backend selected at runtime on Windows
        "pynput.keyboard._win32",
        "pynput.mouse._win32",
        # airpoint subpackages that PyInstaller may not follow automatically
        "airpoint.platform",
        "airpoint.ui.onboarding",
        "airpoint.ui.onboarding.wizard",
        # mediapipe C-extension shims
        "mediapipe.python._framework_bindings",
        "mediapipe.tasks.python.vision.hand_landmarker",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "unittest",
        "email",
        "http",
        "xml",
        "xmlrpc",
        "pydoc",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AirPoint",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # UPX can corrupt Qt and mediapipe DLLs — leave off
    console=False,      # no black console window on startup
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,          # replace with "airpoint/ui/icon.ico" when you have one
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AirPoint",
)
