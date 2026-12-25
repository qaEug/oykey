"""Словник мови: ранг слова за вживаністю та оцінка невідомих слів триграмами."""
from __future__ import annotations

import math
from collections import Counter

from .layouts import DATA

EXTRA_RANK = 5000   # доповнення вважаємо доволі вживаними


class Lexicon:
    def __init__(self, lang: str, words: list[str]):
        self.lang = lang
        self.rank = {w: i for i, w in enumerate(words)}
        self.alphabet = {c for w in words for c in w}
        self._tri: Counter[str] = Counter()
        self._bi: Counter[str] = Counter()
        for w in words:
            s = f"^^{w}$"
            for i in range(2, len(s)):
                self._tri[s[i - 2:i + 1]] += 1
                self._bi[s[i - 2:i]] += 1

    @classmethod
    def load(cls, lang: str) -> "Lexicon":
        """Основний список і, якщо є, власні доповнення extra-<мова>.txt (технічні та розмовні слова)."""
        words = (DATA / "words" / f"{lang}.txt").read_text(encoding="utf-8").split()
        lexicon = cls(lang, words)
        extra = DATA / "words" / f"extra-{lang}.txt"
        if extra.exists():
            for word in extra.read_text(encoding="utf-8").split():
                lexicon.rank.setdefault(word, EXTRA_RANK)
        return lexicon

    def looks_like_word(self, w: str) -> bool:
        return bool(w) and all(c in self.alphabet for c in w)

    def score(self, w: str) -> float:
        """Середня «звичність» літерних трійок: що ближче до нуля, то звичніше."""
        s, size = f"^^{w}$", len(self.alphabet) + 1
        total = sum(
            math.log((self._tri[s[i - 2:i + 1]] + 0.05) / (self._bi[s[i - 2:i]] + 0.05 * size))
            for i in range(2, len(s))
        )
        return total / (len(s) - 2)
