"""Рішення: слово набрано в правильній розкладці чи ні. Мов може бути скільки завгодно."""
from __future__ import annotations

from dataclasses import dataclass

from .layouts import Key, Layout
from .lexicon import Lexicon

MIN_LEN = 3            # коротші слова не вирішуємо окремо
RANK_RATIO = 100       # у стільки разів інше слово має бути вживанішим
TRIGRAM_MARGIN = 2.0   # наскільки «звичнішим» має бути невідоме слово
SHORT_RANK = 300       # короткі слова виправляємо лише з найуживаніших
NOT_FOUND = 10**9
RARE_SHORT = 20_000    # рідкісне трилітерне слово — ненадійний доказ: «idk» = «швл»
EDGE = ".,!?:;\"'()[]{}<>«»/\\-_&^%$#@№*+=~|"


def core(text: str) -> str:
    """Слово без розділових знаків по краях, малими літерами."""
    return text.strip(EDGE).lower()


def core_is_caps(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return len(letters) > 1 and all(c.isupper() for c in letters)


@dataclass(frozen=True)
class Verdict:
    lang: str | None   # куди перемкнути; None — не чіпати
    reason: str        # known / ambiguous / short / digits / exception / dictionary / trigram / unknown

    @property
    def convert(self) -> bool:
        return self.lang is not None


class Decider:
    def __init__(self, layouts: dict[str, Layout], lexicons: dict[str, Lexicon]):
        self.layouts, self.lexicons = layouts, lexicons
        self.exceptions: set[str] = set()

    def judge(self, word: list[tuple[Key, str]]) -> Verdict:
        """word — клавіші разом із розкладкою, у якій кожну натиснуто."""
        keys, langs = [k for k, _ in word], {lang for _, lang in word}
        typed = "".join(self.layouts[lang].char(k) for k, lang in word)
        if typed.lower() in self.exceptions:
            return Verdict(None, "exception")
        if any(c.isdigit() for c in typed):    # саме цифра: Shift+7 українською — це знак питання
            return Verdict(None, "digits")
        if len(langs) > 1:
            return self._judge_mixed(keys)
        if len(keys) < MIN_LEN:
            return Verdict(None, "short")
        return self._judge_whole(keys, langs.pop(), typed)

    def _judge_mixed(self, keys: list[Key]) -> Verdict:
        """Розкладку змінили посеред слова: беремо мову, якою слово справжнє."""
        ranks = [(lex.rank.get(core(self.layouts[lang].read(keys)), NOT_FOUND), lang)
                 for lang, lex in self.lexicons.items()]
        rank, lang = min(ranks)
        return Verdict(lang, "dictionary") if rank < NOT_FOUND else Verdict(None, "unknown")

    def _judge_whole(self, keys: list[Key], lang: str, typed: str) -> Verdict:
        word, here = core(typed), self.lexicons[lang]
        # «ws']» чи «,fps» так не пишуть: знаки тут — це літери іншої розкладки (цієї, базі)
        odd = typed[0] in ",.;:]" or "]" in typed and "[" not in typed or "][" in typed
        rank = None if odd else here.rank.get(word)
        found: list[tuple[int, str]] = []
        guesses: list[tuple[float, str]] = []
        for other, lex in self.lexicons.items():
            if other == lang:
                continue
            raw = self.layouts[other].read(keys)
            alt = core(raw)
            if raw == typed or len(alt) < MIN_LEN:
                continue
            if alt in lex.rank:
                if len(alt) == MIN_LEN and rank is None and lex.rank[alt] > RARE_SHORT:
                    continue
                if rank is not None and raw.lower() != alt:
                    continue  # справжнє слово не міняємо на слово з комою: «беру» = «,the»
                found.append((lex.rank[alt], other))
            elif rank is None and lex.looks_like_word(alt):
                guesses.append((lex.score(alt) - here.score(typed.lower()), other))

        if found:
            best, target = min(found)
            if rank is None or (best + 10) * RANK_RATIO < rank:
                return Verdict(target, "dictionary")
            return Verdict(None, "ambiguous")
        if rank is not None:
            return Verdict(None, "known")
        if core_is_caps(typed):                # DNS, CSRF: скорочення не схожі на слова жодної мови
            return Verdict(None, "unknown")
        if guesses and max(guesses)[0] > TRIGRAM_MARGIN:
            return Verdict(max(guesses)[1], "trigram")
        return Verdict(None, "unknown")

    def short_fits(self, word: list[tuple[Key, str]], lang: str) -> bool:
        """Чи є коротке слово звичним у мові lang (перевірка разом із сусіднім словом)."""
        text = core(self.layouts[lang].read(k for k, _ in word))
        return self.lexicons[lang].rank.get(text, NOT_FOUND) < SHORT_RANK

    def other_lang(self, word: list[tuple[Key, str]]) -> str:
        """Куди перемикати вручну: наступна мова по колу."""
        if len({lang for _, lang in word}) > 1:
            mixed = self._judge_mixed([k for k, _ in word]).lang
            if mixed:
                return mixed
        langs = list(self.layouts)
        return langs[(langs.index(word[-1][1]) + 1) % len(langs)]
