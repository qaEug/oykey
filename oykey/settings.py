"""Налаштування на диску. Лише перемикачі: набраних слів (і винятків) тут бути не може."""
from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULTS = {"auto": True, "greeted": False}     # greeted: вітання вже показано


def folder() -> Path:
    path = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/state") / "oykey"
    path.mkdir(parents=True, exist_ok=True)
    return path


def load() -> dict[str, bool]:
    try:
        raw = json.loads((folder() / "settings.json").read_text(encoding="utf-8"))
        return {k: raw[k] if isinstance(raw.get(k), bool) else v for k, v in DEFAULTS.items()}
    except (OSError, ValueError, AttributeError):   # файлу ще немає або він зіпсований
        return dict(DEFAULTS)


def save(**changes: bool) -> None:
    (folder() / "settings.json").write_text(json.dumps({**load(), **changes}), encoding="utf-8")
