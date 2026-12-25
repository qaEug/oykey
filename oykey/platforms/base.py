"""Контракт платформи: усе, що залежить від операційної системи, ховається за ним."""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..core.engine import Engine, Replace


class NotSupportedYet(NotImplementedError):
    """Платформа запланована, але ще не написана."""


class Platform(ABC):
    name = "?"

    def __init__(self, engine: Engine):
        self.engine = engine

    def setup(self) -> None:
        """Підготувати розкладки. ValueError, якщо чогось бракує."""

    @abstractmethod
    def run(self) -> None:
        """Слухати клавіатуру й передавати натискання в core.router.Router."""

    @abstractmethod
    def apply(self, action: Replace) -> None:
        """Стерти, ввести новий текст, перемкнути розкладку."""

    @abstractmethod
    def current_lang(self) -> str | None:
        """Мова активного вікна: 'en', 'uk'...; None, якщо ця мова нам невідома."""

    @abstractmethod
    def must_stay_silent(self) -> bool:
        """True у полі пароля та в повноекранній грі."""
