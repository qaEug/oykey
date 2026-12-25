"""Черга замін. Одна заміна за раз, а нові натискання людини тим часом чекають.

Без цього швидкий набір змішується із заміною: літери людини потрапляють посеред
стирання, а друга заміна починається, коли перша ще не з'явилася на екрані.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Any, Callable

STUCK = 3.0     # с без жодного поступу: краще пропустити клавіші, ніж «заморозити» клавіатуру


class Injector(threading.Thread):
    def __init__(self, perform: Callable[[Any], None], replay: Callable[[Any], None],
                 report: Callable[[BaseException], None] = lambda e: None):
        super().__init__(name="injector", daemon=True)
        self._perform, self._replay, self._report = perform, replay, report
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._held: deque = deque()
        self._job: Any = None
        self._active = False
        self._progress = 0.0

    @property
    def active(self) -> bool:
        return self._active

    def hold(self, press: Any) -> bool:
        """Викликати на кожне натискання людини. True — клавіша стала в чергу, не пропускати її."""
        with self._lock:
            if not self._active or time.monotonic() - self._progress > STUCK:
                return False
            self._held.append(press)
            return True

    def submit(self, job: Any) -> None:
        with self._lock:
            self._job, self._active, self._progress = job, True, time.monotonic()
        self._wake.set()

    def _next(self) -> tuple[Callable[[Any], None], Any] | None:
        with self._lock:
            self._progress = time.monotonic()
            if self._job is not None:           # заміна важливіша за чергу
                job, self._job = self._job, None
                return self._perform, job
            if self._held:
                return self._replay, self._held.popleft()
            self._active = False
            return None

    def run(self) -> None:
        while True:
            self._wake.wait()
            self._wake.clear()
            while step := self._next():
                try:
                    step[0](step[1])
                except Exception as e:          # черга має рухатися далі за будь-якої помилки
                    self._report(e)
