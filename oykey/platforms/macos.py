"""macOS: заглушка. План: CGEventTap і дозвіл Accessibility."""
from __future__ import annotations

from .base import NotSupportedYet, Platform


class MacPlatform(Platform):
    name = "macOS"

    def run(self) -> None:
        raise NotSupportedYet("macOS: ще не реалізовано")

    def apply(self, action) -> None:
        raise NotSupportedYet("macOS: ще не реалізовано")

    def current_lang(self) -> str | None:
        raise NotSupportedYet("macOS: ще не реалізовано")

    def must_stay_silent(self) -> bool:
        return True  # поки не вміємо перевіряти — мовчимо
