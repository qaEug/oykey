"""Обіцянки з README, які має перевіряти машина: без мережі, без запису набраного, без чужого тексту."""
import ast
import random
from pathlib import Path

import oykey
from oykey.app import build_engine
from oykey.core.engine import Engine
from oykey.core.layouts import Key
from oykey.core.router import Press, Router

ROOT = Path(oykey.__file__).parent
FORBIDDEN = {"socket", "ssl", "http", "urllib", "ftplib", "smtplib", "asyncio", "subprocess", "requests",
             "logging.handlers", "pickle", "winreg", "webbrowser", "xmlrpc"}


def test_program_has_no_network_and_starts_nothing():
    for path in ROOT.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            # реєстр дозволено лише там, де вмикається автозапуск
            forbidden = FORBIDDEN - ({"winreg"} if path.name == "autostart.py" else set())
            assert not ({n.split(".")[0] for n in names} | set(names)) & forbidden, path
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in {"eval", "exec", "__import__"}, path


def test_core_never_logs_or_writes():
    for path in (ROOT / "core").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        for word in ("logging", "print(", "open(", "write_text"):
            assert word not in text, (path.name, word)


def test_never_deletes_text_the_person_did_not_just_type():
    """Випадкові дії: набір, стирання, Shift, вставка, зміна розкладки, Caps Lock, інше вікно."""
    decider = build_engine().decider
    layouts, codes = decider.layouts, list(decider.layouts["en"].base)
    words = [layouts["uk"].keys_for(w) for w in list(decider.lexicons["uk"].rank)[:2000] if "ґ" not in w]
    replaced = 0
    for seed in range(120):
        r = random.Random(seed)
        decider.exceptions.clear()
        router = Router(Engine(decider, auto=seed % 5 > 0))
        text, mine, lang, now, where, caps = ["#"] * 30, 30, "en", 0.0, 1, False

        def press(code, down=True, **kw):
            nonlocal text, lang, now, replaced
            now += 0.03
            swallow, a = router.feed(Press(code, down, now, lang, where, caps=caps, **kw))
            if a:
                replaced += 1
                assert a.delete <= len(text) - mine, seed
                text, lang = text[:len(text) - a.delete] + list(a.insert), a.lang
            return swallow

        for _ in range(250):
            x = r.random()
            if x < 0.65:
                for k in r.choice(words) if x < 0.55 else [Key(r.choice(codes), r.random() < 0.2)]:
                    if not press(k.code, shift=k.shift):
                        text += layouts[lang].char(Key(k.code, k.shift, caps))
                if not press("Space"):
                    text.append(" ")
            elif x < 0.78:
                for _ in range(r.randint(1, 9)):
                    press("Backspace")
                    text = text[:-1] or ["#"]
                mine = min(mine, len(text))
            elif x < 0.90:
                for down in (True, False, True, False):
                    press("ShiftLeft", down)
            elif x < 0.93:
                press("KeyU", command=True, altgr=True)
                text.append("ґ")
            elif x < 0.96:
                press("KeyV", command=True)
                text += "вставка"
                mine = len(text)
            elif x < 0.98:
                lang = r.choice(["en", "uk"])
            elif x < 0.985:
                press("Enter", chat=True)
                text.append("\n")
                mine = len(text)
            elif x < 0.993:
                caps = not caps
                press("CapsLock")
            else:
                where, mine = where + 1, len(text)
    assert replaced > 1000
