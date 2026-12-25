"""Складання докупи: які мови ввімкнено і який рушій працює."""
from __future__ import annotations

from .core.decide import Decider
from .core.engine import Engine
from .core.layouts import load_layout
from .core.lexicon import Lexicon

DEFAULT_LANGS = ("en", "uk")


def build_engine(langs=DEFAULT_LANGS, auto: bool = True) -> Engine:
    return Engine(Decider({x: load_layout(x) for x in langs}, {x: Lexicon.load(x) for x in langs}), auto)
