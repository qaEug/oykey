"""Linux: заглушка. План: evdev + uinput, окремо для X11 і Wayland."""
from __future__ import annotations

from .base import NotSupportedYet, Platform


class LinuxPlatform(Platform):
    name = "Linux"

    def run(self) -> None:
        raise NotSupportedYet("Linux: ще не реалізовано")

    def apply(self, action) -> None:
        raise NotSupportedYet("Linux: ще не реалізовано")

    def current_lang(self) -> str | None:
        raise NotSupportedYet("Linux: ще не реалізовано")

    def must_stay_silent(self) -> bool:
        return True  # поки не вміємо перевіряти — мовчимо
