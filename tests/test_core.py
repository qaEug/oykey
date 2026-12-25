import pytest

from oykey.app import build_engine
from oykey.core.decide import Decider
from oykey.core.engine import Engine
from oykey.core.layouts import Layout, available, load_layout
from oykey.core.lexicon import Lexicon
from oykey.platforms import NotSupportedYet, platform_class


@pytest.fixture(scope="module")
def base():
    return build_engine().decider


@pytest.fixture
def engine(base):
    base.exceptions.clear()
    return Engine(base)


class Screen:
    """Уявне текстове поле: виконує те саме, що робитиме платформа."""

    def __init__(self, engine, lang):
        self.e, self.lang, self.text = engine, lang, ""

    def do(self, action):
        if action:
            assert action.delete <= len(self.text)
            self.text = self.text[:len(self.text) - action.delete] + action.insert
            self.lang = action.lang
        return action

    def press(self, keys):
        for k in keys:
            self.e.key(k, self.lang)
            self.text += self.e.decider.layouts[self.lang].char(k)

    def space(self):
        if not self.do(self.e.space()):
            self.text += " "

    def backspace(self):
        self.e.backspace()
        self.text = self.text[:-1]

    def type_meaning(self, text, meant):
        """Людина хоче набрати text мовою meant, не дивлячись на розкладку."""
        for i, w in enumerate(text.split(" ")):
            if i:
                self.space()
            self.press(self.e.decider.layouts[meant].keys_for(w))


def judge(d, word, lang):
    keys = d.layouts[lang].keys_for(word)
    v = d.judge([(k, lang) for k in keys])
    return d.layouts[v.lang].read(keys) if v.convert else None


@pytest.mark.parametrize("typed,lang,want", [
    ("ghbdsn", "en", "привіт"), ("Ghbdsn", "en", "Привіт"), ("lzre.", "en", "дякую"),
    ("руддщ", "uk", "hello"), ("еру", "uk", "the"), ("руддщб", "uk", "hello,"),
    ("ghbdsn/", "en", "привіт."), ("ghbdsn?", "en", "привіт,"),
    ("cghfdb&", "en", "справи?"), ("ws']", "en", "цієї"), ("vj][", "en", "моїх"), (",fps", "en", "базі"), ("руддщ?", "uk", "hello&"),
])
def test_fixes(base, typed, lang, want):
    assert judge(base, typed, lang) == want


@pytest.mark.parametrize("typed,lang", [
    ("hello", "en"), ("hello,", "en"), ("привіт", "uk"), ("here", "en"), ("руку", "uk"), ("git", "en"),
    ("sudo", "en"), ("kubectl", "en"), ("in", "en"), ("ghbdsn1", "en"), ("дрон", "uk"), ("бджола", "uk"),
    ("беру", "uk"), ("рук", "uk"), ("брук", "uk"), ("філію", "uk"),
])
def test_leaves_alone(base, typed, lang):
    assert judge(base, typed, lang) is None


def test_auto_on_space_and_next_word(engine):
    s = Screen(engine, "en")
    s.type_meaning("привіт друже ", "uk")
    assert (s.text, s.lang) == ("привіт друже ", "uk")


def test_short_words_follow_the_long_one(engine):
    s = Screen(engine, "en")
    s.type_meaning("я не знаю ", "uk")
    assert s.text == "я не знаю "


def test_hotkey_undoes_auto_and_remembers(engine):
    s = Screen(engine, "en")
    s.type_meaning("привіт ", "uk")
    s.do(engine.hotkey())
    assert (s.text, s.lang) == ("ghbdsn ", "en")
    s.type_meaning("привіт ", "uk")
    assert s.text == "ghbdsn ghbdsn "          # рука повернула: більше не чіпаємо
    s.do(engine.hotkey())                      # рука виправила: виняток знято
    s.lang = "en"
    s.type_meaning("привіт ", "uk")
    assert s.text == "ghbdsn привіт привіт "


def test_backspace_after_auto_is_just_backspace(engine):
    """Стирання не має вчити винятків: інакше слово «то працює, то ні»."""
    s = Screen(engine, "en")
    s.type_meaning("привіт ", "uk")
    for _ in range(7):
        s.backspace()
    assert s.text == ""
    s.lang = "en"
    s.type_meaning("привіт ", "uk")
    assert s.text == "привіт "


def test_layout_changed_in_the_middle_of_a_word(engine):
    """Перша літера в одній розкладці, решта в іншій: вона не має лишатися."""
    s = Screen(engine, "uk")
    keys = engine.decider.layouts["uk"].keys_for("привіт")
    s.press(keys[:1])
    s.lang = "en"
    s.press(keys[1:])
    assert s.text == "пhbdsn"
    s.space()
    assert (s.text, s.lang) == ("привіт ", "uk")


def test_backspace_over_the_space_returns_to_the_word(engine):
    engine.auto = False
    s = Screen(engine, "en")
    s.type_meaning("привіт ", "uk")
    s.backspace()
    s.do(engine.hotkey())
    assert s.text == "привіт"


def test_hotkey_toggles_before_and_after_space(engine):
    engine.auto = False
    s = Screen(engine, "en")
    s.type_meaning("руку", "uk")
    for want in ("руку", "here", "руку"):
        s.do(engine.hotkey())
        assert s.text == want
    s.space()
    s.do(engine.hotkey())
    assert (s.text, s.lang) == ("here ", "en")


def test_typing_goes_on_after_hotkey(engine):
    s = Screen(engine, "en")
    s.type_meaning("при", "uk")
    s.do(engine.hotkey())
    s.type_meaning("віт ", "uk")
    assert s.text == "привіт "


def test_reset_forgets(engine):
    s = Screen(engine, "en")
    s.type_meaning("привіт", "uk")
    engine.reset()
    assert engine.hotkey() is None and engine.space() is None


def test_text_is_not_in_repr(engine):
    s = Screen(engine, "en")
    s.type_meaning("привіт", "uk")
    assert "привіт" not in repr(engine.space())


def test_third_language_needs_no_code_changes(base):
    en = base.layouts["en"]
    greek = Layout("el", "Ελληνικά", {**en.base, "KeyU": "θ", "KeyA": "α", "KeyL": "λ", "KeyS": "σ"}, en.shift)
    d = Decider({**base.layouts, "el": greek}, {**base.lexicons, "el": Lexicon("el", ["θαλασσα"])})
    assert d.judge([(k, "en") for k in greek.keys_for("θαλασσα")]).lang == "el"
    assert judge(d, "ghbdsn", "en") == "привіт"


def test_every_layout_file_is_complete():
    keysets = {frozenset(load_layout(x).base) for x in available()}
    assert len(keysets) == 1 and {"en", "uk"} <= set(available())


def test_word_list_has_only_letters_of_its_language(base):
    allowed = {"en": set("abcdefghijklmnopqrstuvwxyz"), "uk": set("абвгґдеєжзиіїйклмнопрстуфхцчшщьюя'")}
    for lang, letters in allowed.items():
        assert set("".join(base.lexicons[lang].rank)) <= letters
        assert len(base.lexicons[lang].rank) > 30_000


@pytest.mark.parametrize("word", """DNS CSRF XSS idk SIEM VPN sudo nmap github.com https://example.com
    user@example.com /etc/passwd C:\\Users arr[i] i++ != => foo() -sV""".split())
def test_technical_text_is_left_alone(base, word):
    assert judge(base, word, "en") is None


@pytest.mark.parametrize("typed,want", [("тьфз", "nmap"), ("ігвщ", "sudo"), ("ВТІ", "DNS")])
def test_technical_words_are_fixed(base, typed, want):
    assert judge(base, typed, "uk") == want


def test_held_key_is_not_a_word(engine):
    s = Screen(engine, "en")
    s.press(engine.decider.layouts["en"].keys_for("w" * 500))
    assert engine.hotkey() is None and len(engine._word) <= 40


def test_backspace_inside_a_skipped_word_keeps_it_skipped(engine):
    engine.skip_word()
    engine.backspace()
    s = Screen(engine, "en")
    s.type_meaning("привіт ", "uk")
    assert s.text == "ghbdsn "


@pytest.mark.parametrize("system", ["darwin", "linux"])
def test_platform_stubs_say_so(engine, system):
    p = platform_class(system)(engine)
    assert p.must_stay_silent()
    with pytest.raises(NotSupportedYet):
        p.run()
