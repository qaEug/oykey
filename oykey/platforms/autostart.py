"""Запуск разом із Windows: один рядок у розділі Run цього користувача. Прав адміністратора не треба.

Увімкнути й вимкнути можна в меню значка або в самій Windows (Диспетчер завдань, автозапуск).
"""
from __future__ import annotations

import sys
import winreg
from pathlib import Path

RUN, NAME = r"Software\Microsoft\Windows\CurrentVersion\Run", "oykey"


def command() -> str:
    """Що запускати: сам oykey.exe або start.pyw через pythonw, тобто без вікна консолі."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    python = Path(sys.executable)
    quiet = python.with_name("pythonw.exe")
    start = Path(__file__).resolve().parents[2] / "start.pyw"
    return f'"{quiet if quiet.exists() else python}" "{start}"'


def is_enabled() -> bool:
    """Так, лише якщо рядок запускає саме цю копію програми: теку могли перенести."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            return str(winreg.QueryValueEx(key, NAME)[0]).lower() == command().lower()
    except OSError:
        return False


def set_enabled(on: bool) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        if on:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, command())
        else:
            try:
                winreg.DeleteValue(key, NAME)
            except FileNotFoundError:
                pass
