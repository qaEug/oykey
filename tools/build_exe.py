"""Збирає dist\\oykey.exe: один файл, у якому вже є Python. Потрібен лише PyInstaller.

    python -m pip install pyinstaller
    python tools/build_exe.py
"""
import os
import sys
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from oykey import __version__

BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
numbers = tuple(map(int, __version__.split("."))) + (0,)
info = {"CompanyName": "Eugene (qaEug)", "FileDescription": "oykey", "FileVersion": __version__,
        "InternalName": "oykey", "LegalCopyright": "MIT, Eugene (qaEug)", "OriginalFilename": "oykey.exe",
        "ProductName": "oykey", "ProductVersion": __version__}
rows = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in info.items())
version = BUILD / "version.txt"         # це видно у властивостях файлу
version.write_text(f"""VSVersionInfo(
    ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),
    kids=[StringFileInfo([StringTable("040904B0", [{rows}])]),
          VarFileInfo([VarStruct("Translation", [1033, 1200])])])
""", encoding="utf-8")

os.chdir(ROOT)
PyInstaller.__main__.run([
    "start.pyw", "--name=oykey", "--onefile", "--windowed", "--noupx", "--clean", "--noconfirm",
    f"--icon={ROOT / 'oykey/data/icons/uk.ico'}", f"--version-file={version}", f"--specpath={BUILD}",
    f"--workpath={BUILD}", f"--distpath={ROOT / 'dist'}",
    f"--add-data={ROOT / 'oykey/data'}{os.pathsep}oykey/data", f"--add-data={ROOT / 'LICENSE'}{os.pathsep}.",
    "--hidden-import=oykey.platforms.windows", "--hidden-import=oykey.platforms.tray",
    # програма бачить клавіатуру, тож мережевих модулів Python у файлі бути не повинно
    *(f"--exclude-module={m}" for m in ("socket", "_socket", "ssl", "_ssl", "http", "urllib.request", "email",
                                        "asyncio", "ftplib", "xmlrpc", "logging.handlers")),
])
