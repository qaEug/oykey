"""Перетворює потік натискань на команди рушієві. Спільне для всіх систем.

Платформа лише описує натискання (Press), а цей модуль вирішує, що воно означає:
літера, пробіл, подвійний Shift чи щось, після чого слово треба забути.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .engine import Engine, Replace
from .layouts import Key

SHIFTS = ("ShiftLeft", "ShiftRight")
IGNORED = ("CapsLock", "NumLock", "ControlLeft", "ControlRight", "AltLeft", "AltRight",
           "MetaLeft", "MetaRight")


@dataclass(frozen=True)
class Press:
    code: str = field(repr=False)    # "KeyQ", "Space"...; "" — невідома клавіша
    down: bool
    time: float                      # секунди
    lang: str | None = None          # мова активного вікна; None — не наша
    where: object = None             # яке поле активне: змінилося — слово забуто
    shift: bool = False
    caps: bool = False
    command: bool = False            # затиснуто Ctrl, Alt або Win
    altgr: bool = False              # правий Alt: ним набирають ґ
    chat: bool = False               # програма, де Enter завершує думку, а не вхід за паролем


class DoubleTap:
    """Два короткі натискання Shift поспіль, без інших клавіш між ними."""
    HOLD = 0.30     # довше тримали — це вже не дотик
    GAP = 0.40      # пауза між дотиками

    def __init__(self):
        self.cancel()

    def cancel(self) -> None:
        self._down: tuple[str, float] | None = None
        self._first: tuple[str, float] | None = None

    def feed(self, p: Press) -> bool:
        if p.code not in SHIFTS or p.command:
            self.cancel()
            return False
        if p.down:
            if self._down and self._down[0] != p.code:
                self.cancel()                  # обидва Shift разом
            elif not self._down:               # повтори від утримання не рахуємо
                self._down = (p.code, p.time)
            return False
        down, self._down = self._down, None
        if not down or down[0] != p.code or p.time - down[1] > self.HOLD:
            self._first = None
            return False
        if self._first and self._first[0] == p.code and down[1] - self._first[1] <= self.GAP:
            self._first = None
            return True
        self._first = (p.code, p.time)
        return False


class Router:
    def __init__(self, engine: Engine):
        self.engine, self.tap, self._where = engine, DoubleTap(), None

    def forget(self) -> None:
        self.engine.reset()
        self.tap.cancel()

    def feed(self, p: Press) -> tuple[bool, Replace | None]:
        """(чи проковтнути клавішу, що замінити)."""
        if p.where != self._where:
            self._where = p.where
            self.engine.reset()
        if self.tap.feed(p):
            return False, self.engine.hotkey()
        if not p.down or p.code in SHIFTS or p.code in IGNORED:
            return False, None
        if p.altgr and p.lang is not None:
            self.engine.skip_word()
            return False, None
        if p.command or p.lang is None:
            self.engine.reset()
            return False, None
        if p.code == "Space":
            action = self.engine.space()
            return action is not None, action
        if p.code == "Enter" and p.chat and not p.shift:
            action = self.engine.enter()
            return action is not None, action
        if p.code == "Backspace":
            self.engine.backspace()
        else:
            self.engine.key(Key(p.code, p.shift, p.caps), p.lang)   # невідома клавіша сама все скине
        return False, None
