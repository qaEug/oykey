"""Рушій: пам'ятає останні слова й каже, що замінити. Про операційну систему не знає нічого.

Приватність: набране живе лише в цих змінних. Нічого не писати в лог чи на диск.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .decide import Decider
from .layouts import SPACE, Key

Typed = list[tuple[Key, str]]           # клавіша та розкладка, у якій її натиснуто
MAX_WORD = 40                           # довше — не слово: затиснута клавіша, код, випадковий рядок


@dataclass(frozen=True)
class Replace:
    """Завдання для платформи: стерти delete символів і натиснути keys у розкладці lang."""
    delete: int
    keys: tuple[Key, ...] = field(repr=False)
    lang: str
    insert: str = field(repr=False)     # той самий результат текстом: запасний шлях і тести


class Engine:
    """Методи викликають ДО того, як клавіша дійшла до програми.

    Якщо space() повернув Replace, пробіл уже враховано в ньому: саму клавішу не пропускати.
    Якщо Replace повернув enter(), платформа натискає Enter сама, коли заміну закінчено.
    """

    def __init__(self, decider: Decider, auto: bool = True):
        self.decider, self.auto = decider, auto
        self.reset()

    def reset(self) -> None:
        """Клік мишею, стрілка, Enter, інше вікно, поле пароля: усе забути."""
        self._word: Typed = []                 # слово, яке набирають зараз
        self._last: Typed = []                 # завершене слово, після нього рівно один пробіл
        self._short: list[Typed] = []          # короткі слова, що чекають на довше
        self._auto_from: str | None = None     # що стояло до щойно зробленого автовиправлення
        self._skip = False                     # у слові є літера, якої ми не бачимо: не чіпати його

    def _text(self, word: Typed) -> str:
        return "".join(self.decider.layouts[lang].char(k) for k, lang in word)

    def _replace(self, words: list[Typed], lang: str, spaced: bool, typed_space: bool) -> Replace:
        """Замінити words на них же в розкладці lang. typed_space: чи пробіл уже на екрані."""
        keys: list[Key] = []
        for word in words:
            keys += [k for k, _ in word] + [SPACE]
        if not spaced:
            keys.pop()
        delete = sum(map(len, words)) + len(words) - 1 + (spaced and typed_space)
        return Replace(delete, tuple(keys), lang, self.decider.layouts[lang].read(keys))

    def skip_word(self) -> None:
        """AltGr+літера (ґ) чи задовгий рядок: як це слово виглядає, ми не знаємо, тож пропускаємо його до пробілу."""
        self.reset()
        self._skip = True

    def key(self, key: Key, lang: str) -> None:
        if self._skip:
            return
        if not self.decider.layouts[lang].char(key):
            self.reset()
            return
        if len(self._word) >= MAX_WORD:
            self.skip_word()
            return
        self._last, self._auto_from = [], None
        self._word.append((key, lang))         # розкладка могла змінитися посеред слова: це нормально

    def space(self) -> Replace | None:
        return self._finish(spaced=True)

    def enter(self) -> Replace | None:
        """Enter у чаті: виправити останнє слово, перш ніж повідомлення піде. Після Enter усе забуто."""
        action = self._finish(spaced=False)
        self.reset()
        return action

    def _finish(self, spaced: bool) -> Replace | None:
        """Слово завершено. spaced: пробілом (його додасть заміна) чи клавішею Enter."""
        self._auto_from = None
        if not self._word:
            self.reset()
            return None
        word, self._word = self._word, []
        self._last = word
        if not self.auto:
            return None
        verdict = self.decider.judge(word)
        if verdict.reason == "short":
            self._short.append(word)
            return None
        waiting, self._short = self._short, []
        if verdict.lang is None:
            return None
        group = [word]
        for prev in reversed(waiting):         # підтягнути сусідні короткі слова
            if prev[-1][1] != word[-1][1] or not self.decider.short_fits(prev, verdict.lang):
                break
            group.insert(0, prev)
        self._auto_from = self._text(word).lower()
        self._last = [(k, verdict.lang) for k, _ in word]
        return self._replace(group, verdict.lang, spaced, typed_space=False)

    def backspace(self) -> None:
        if self._skip:                         # скільки стерто з такого слова, ми теж не знаємо
            return
        self._auto_from = None
        if self._word:
            self._word.pop()
        elif self._last:                       # стерли пробіл: повертаємося до слова
            self._word, self._last = self._last, []
            if self._short and self._short[-1] == self._word:
                self._short.pop()
        else:
            self.reset()

    def hotkey(self) -> Replace | None:
        """Виправити останнє слово; повторно — наступна мова, далі знову початкова.

        Рука важливіша за словник: повернули автовиправлення — слово стає винятком,
        виправили вручну — перестає ним бути.
        """
        spaced = not self._word
        word = self._word or self._last
        if not word:
            return None
        target = self.decider.other_lang(word)
        before, was_auto = self._text(word).lower(), self._auto_from
        fixed: Typed = [(k, target) for k, _ in word]
        self.decider.exceptions.discard(before)
        if was_auto is not None and self._text(fixed).lower() == was_auto:
            self.decider.exceptions.add(was_auto)
        self._auto_from, self._short = None, []
        if spaced:
            self._last = fixed
        else:
            self._word = fixed
        return self._replace([word], target, spaced, typed_space=True)
