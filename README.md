<h1><img src="docs/header-en.png" alt="oykey"></h1>

Fixes words typed in the wrong keyboard layout on Windows: `ghbdsn` → `привіт`, `руддщ` → `hello`.
English and Ukrainian. [Українською](README.uk.md)

**Beta.** Tested on one laptop with Windows 11: Notepad, Brave and Telegram.

## Run

1. Download `oykey.exe` from the [latest release](https://github.com/qaEug/oykey/releases/latest). Python is not needed.
2. Put the file in a folder where it will stay and double-click it.
3. The file is not signed, so Windows may show "Windows protected your PC": **More info → Run anyway**.
   You can first compare the file with the SHA-256 in the release notes: `Get-FileHash oykey.exe`.
4. An icon appears near the clock (or under the **^** arrow): "Ї" for Ukrainian, "Y" for English, two bars when paused.

To remove it: untick **Запускати разом із Windows** (start with Windows) in the icon menu, choose **Вийти** (exit), then
delete the file and the `%LOCALAPPDATA%\oykey` folder.

From source: install [Python](https://www.python.org/downloads/) 3.11 or newer, download this repository
(**Code → Download ZIP**) and double-click `start.pyw`. No other packages are needed.

Both layouts, English and Ukrainian, must be added in Windows. The menu is in Ukrainian for now.

- **Space**: a word typed in the wrong layout is fixed, and the layout is switched.
- **Shift twice**: fix the last word by hand. Shift twice again: put it back.
- **Enter**: in messengers (Telegram, Signal, Viber, Discord, Slack, Teams, WhatsApp) and Notepad the last word is fixed too,
  before the message is sent.
- **Icon menu**: turn everything or only automatic fixing off, start with Windows, or exit.

## Your keystrokes

To do its job, oykey sees every key you press, the same way a keylogger would. So check it, don't trust it:

- It has no network code and starts no other programs. A [test](tests/test_privacy.py) enforces that.
- Only the current word and the one or few before it are kept, in memory. Typed text is never written to disk.
- The log (`%LOCALAPPDATA%\oykey\oykey.log`) holds technical errors and names of programs, no typed text.
- An antivirus may still warn about a program that listens to the keyboard.
- On a computer that isn't yours, ask its administrator first.

## Known limits

- **Passwords:** password fields are recognised in classic Windows programs, not in browsers. If a password contains
  spaces, turn automatic fixing off before typing it.
- Automatic fixing stays off in terminals, code editors and password managers. In JetBrains IDEs, remote desktops
  and virtual machines oykey does nothing at all.
- In other programs, browsers included, the last word before Enter is not fixed: Enter often completes a password there.
- A messenger's own passcode looks like a message to oykey: type it in the right layout.
- In fields that change text themselves (autocomplete, auto-closing brackets) a letter may be lost or left over.
- Windows of programs run as administrator can't be reached.
- oykey pauses while a program is full screen.

## Develop

`python -m pytest` runs the tests. `python tools/selftest.py` and `python tools/selftest.py brave` type test words on a
real Windows machine and check the result. The logic is in `oykey/core`, and `oykey/platforms` holds one file per system:
Windows works, macOS and Linux are stubs. A new language needs a layout, a word list and an icon in `oykey/data`, plus its
code in `oykey/app.py` and `oykey/platforms/windows.py`.

## License

Code: [MIT](LICENSE). Word lists: [CC BY-SA 4.0](oykey/data/words/NOTICE.md).

Header fonts: [Kyiv Region Type](https://rentafont.com/fonts/kyiv-region-type) by Dmytro Rastvortsev and White Studio Design, [Fixel](https://github.com/MacPaw/Fixel) by MacPaw and AlfaBravo.
