"""Збирає oykey/data/words/en.txt та uk.txt. Потрібне лише тому, хто оновлює словники.

pip install wordfreq spylls
Орфографічні словники (index.aff, index.dic) — з npm-пакетів dictionary-en і dictionary-uk:
python tools/make_words.py <тека dictionary-en> <тека dictionary-uk>
"""
import re
import sys
from pathlib import Path

from spylls.hunspell import Dictionary
from wordfreq import top_n_list

OUT = Path(__file__).resolve().parent.parent / "oykey/data/words"
LANGS = {"en": (r"[a-z]+", 40_000, "ai"), "uk": (r"[абвгґдеєжзиіїйклмнопрстуфхцчшщьюя']+", 100_000, "аіїєузвйояб")}


def make(lang: str, folder: str) -> None:
    letters, size, single = LANGS[lang]
    spell, words = Dictionary.from_files(str(Path(folder) / "index")), []
    for word in top_n_list(lang, 300_000):
        word = word.replace("\u2019", "'")
        if not re.fullmatch(letters, word) or len(word) == 1 and word not in single:
            continue
        if word in single or any(spell.lookup(w) for w in {word, word.capitalize(), word.upper()}):
            words.append(word)
        if len(words) == size:
            break
    (OUT / f"{lang}.txt").write_text("\n".join(words) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    for lang, folder in zip(LANGS, sys.argv[1:], strict=True):
        make(lang, folder)
