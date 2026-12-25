"""Розкладки: яка фізична клавіша який символ дає.

Клавіші названо за місцем на клавіатурі (KeyQ, Comma...), а не за кодами
Windows, macOS чи Linux. Тому нова мова — це лише JSON-файл у data/layouts
і список слів у data/words, а не новий код.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


@dataclass(frozen=True, slots=True)
class Key:
    """Одне натискання: місце клавіші, чи був Shift, чи ввімкнено Caps Lock."""
    code: str
    shift: bool = False
    caps: bool = False


SPACE = Key("Space")


@dataclass(frozen=True)
class Layout:
    lang: str
    name: str
    base: dict[str, str]
    shift: dict[str, str]

    def char(self, key: Key) -> str:
        """Символ клавіші; порожній рядок, якщо клавіші в розкладці немає."""
        if key.code == "Space":
            return " "
        shift = key.shift
        if key.caps and self.base.get(key.code, "").isalpha():
            shift = not shift                  # Caps Lock діє лише на літери
        if not shift:
            return self.base.get(key.code, "")
        return self.shift.get(key.code) or self.base.get(key.code, "").upper()

    def read(self, keys) -> str:
        return "".join(self.char(k) for k in keys)

    @cached_property
    def _reverse(self) -> dict[str, Key]:
        table: dict[str, Key] = {}
        for shift in (False, True):
            for code in self.base:
                table.setdefault(self.char(Key(code, shift)), Key(code, shift))
        return table

    def keys_for(self, text: str) -> list[Key]:
        """Зворотна дія: якими клавішами набрати текст (KeyError, якщо ніяк)."""
        return [self._reverse[c] for c in text]


def available() -> list[str]:
    return sorted(p.stem for p in (DATA / "layouts").glob("*.json"))


def load_layout(lang: str) -> Layout:
    raw = json.loads((DATA / "layouts" / f"{lang}.json").read_text(encoding="utf-8"))
    return Layout(raw["lang"], raw["name"], raw["base"], raw["shift"])
