"""Вибір платформи. Модуль імпортується лише для поточної системи."""
from __future__ import annotations

import sys

from .base import NotSupportedYet, Platform


def platform_class(system: str = sys.platform) -> type[Platform]:
    if system == "win32":
        from .windows import WindowsPlatform as cls
    elif system == "darwin":
        from .macos import MacPlatform as cls
    elif system.startswith("linux"):
        from .linux import LinuxPlatform as cls
    else:
        raise NotSupportedYet(f"Невідома система: {system}")
    return cls
