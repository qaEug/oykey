import pytest

from oykey.app import build_engine
from oykey.core.layouts import Key, load_layout
from oykey.core.router import DoubleTap, Press, Router


class Hand:
    """Рука на клавіатурі: натискає клавіші й веде уявний екран."""

    def __init__(self, router):
        self.r, self.t, self.lang, self.where, self.text = router, 0.0, "en", 1, ""

    def press(self, code, down, **kw):
        self.t += 0.02
        swallow, a = self.r.feed(Press(code, down, self.t, self.lang, self.where, **kw))
        if a:
            self.text = self.text[:len(self.text) - a.delete] + a.insert
            self.lang = a.lang
        return swallow, a

    def tap(self, code, **kw):
        swallow, _ = self.press(code, True, **kw)
        if not swallow and code == "Space":
            self.text += " "
        elif not swallow and code == "Backspace":
            self.text = self.text[:-1]
        elif not swallow:
            self.text += self.r.engine.decider.layouts[self.lang].char(
                Key(code, kw.get("shift", False), kw.get("caps", False)))
        return self.press(code, False, **kw)[1]

    def word(self, text):
        for k in self.r.engine.decider.layouts["uk"].keys_for(text):
            self.tap(k.code)

    def shift2(self, side="ShiftLeft", wait=0.0):
        self.tap(side)
        self.t += wait
        return self.tap(side)


@pytest.fixture
def hand():
    return Hand(Router(build_engine(auto=False)))


def test_double_shift_fixes_and_returns(hand):
    hand.word("привіт")
    hand.shift2()
    assert (hand.text, hand.lang) == ("привіт", "uk")
    hand.shift2()
    assert (hand.text, hand.lang) == ("ghbdsn", "en")


def test_after_space(hand):
    hand.word("привіт")
    hand.tap("Space")
    hand.shift2()
    assert hand.text == "привіт "


def test_manual_mode_never_acts_alone(hand):
    for w in ("привіт", "друже", "дякую"):
        hand.word(w)
        hand.tap("Space")
    assert hand.text == "ghbdsn lhe;t lzre. "


def test_slow_or_mixed_shifts_do_nothing(hand):
    hand.word("привіт")
    assert hand.shift2(wait=0.6) is None
    hand.t += 1
    hand.tap("ShiftLeft")
    assert hand.tap("ShiftRight") is None


def test_shift_for_capitals_is_not_a_tap(hand):
    for code in ("KeyG", "KeyH"):
        hand.press("ShiftLeft", True)
        hand.tap(code, shift=True)
        assert hand.press("ShiftLeft", False)[1] is None
    assert hand.text == "GH"


def test_held_shift_is_not_a_tap():
    t = DoubleTap()
    seq = [(True, 0), (True, .1), (True, .5), (False, .6), (True, .65), (False, .7)]
    assert not any(t.feed(Press("ShiftLeft", d, x)) for d, x in seq)


@pytest.mark.parametrize("breaker", ["", "other window", "ctrl"])
def test_forgets_word(hand, breaker):
    hand.word("привіт")
    if breaker == "other window":
        hand.where = 2
    elif breaker == "ctrl":
        hand.press("KeyV", True, command=True)
    else:
        hand.press("", True)            # стрілка, Enter тощо
    assert hand.shift2() is None


def test_caps_lock_affects_letters_only():
    en, uk = load_layout("en"), load_layout("uk")
    k = Key("Semicolon", caps=True)
    assert (en.char(k), uk.char(k)) == (";", "Ж")
    assert en.char(Key("KeyA", shift=True, caps=True)) == "a"


def test_press_repr_hides_key():
    assert "KeyQ" not in repr(Press("KeyQ", True, 0.0))


def test_auto_fixes_a_real_sentence():
    hand = Hand(Router(build_engine(auto=True)))
    want = "пишу на англійській розкладці і воно не конвертує само "
    for w in want.split():
        for k in load_layout("uk").keys_for(w):
            hand.tap(k.code)
        hand.tap("Space")
    assert (hand.text, hand.lang) == (want, "uk")


def test_settings(tmp_path, monkeypatch):
    from oykey import settings
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert settings.load() == {"auto": True, "greeted": False}
    settings.save(auto=False)
    settings.save(greeted=True)
    assert settings.load() == {"auto": False, "greeted": True}
    (settings.folder() / "settings.json").write_text("[broken")
    assert settings.load() == settings.DEFAULTS


def test_word_with_altgr_letter_is_left_alone():
    """ґ на розширеній розкладці — це AltGr+г. Рештки слова не можна судити окремо."""
    hand = Hand(Router(build_engine(auto=True)))
    hand.press("KeyU", True, command=True, altgr=True)
    for k in load_layout("uk").keys_for("привіт"):
        hand.tap(k.code)
    hand.tap("Space")
    assert hand.text == "ghbdsn "
    hand.word("привіт")
    hand.tap("Space")
    assert hand.text == "ghbdsn привіт "


def chat_hand(auto=True):
    return Hand(Router(build_engine(auto=auto)))


@pytest.mark.parametrize("phrase", ["привіт", "я не знаю", "привіт друже", "добре дякую"])
def test_enter_in_a_chat_fixes_the_last_word_first(phrase):
    hand = chat_hand()
    words = phrase.split()
    for i, w in enumerate(words):
        if i:
            hand.tap("Space")
        hand.word(w)
    hand.press("Enter", True, chat=True)
    assert hand.text == phrase                     # без зайвого пробілу в кінці
    assert hand.shift2() is None                   # повідомлення пішло: виправляти вже нічого


@pytest.mark.parametrize("kw", [{"chat": False}, {"chat": True, "shift": True}, {"chat": True, "command": True}])
def test_enter_elsewhere_is_left_alone(kw):
    """У браузері Enter може завершувати пароль, а Shift+Enter і Ctrl+Enter мають власне значення."""
    hand = chat_hand()
    hand.word("привіт")
    assert hand.press("Enter", True, **kw) == (False, None)
    assert hand.text == "ghbdsn"


def test_enter_after_a_good_word_or_in_manual_mode_passes():
    hand = chat_hand()
    for k in load_layout("en").keys_for("hello"):
        hand.tap(k.code)
    assert hand.press("Enter", True, chat=True) == (False, None)
    hand = chat_hand(auto=False)
    hand.word("привіт")
    assert hand.press("Enter", True, chat=True) == (False, None)
