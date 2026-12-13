# Nikon Z Language Unlock

A small **cross-platform terminal app** (Textual) that unlocks the full menu-language list on
China-region Nikon Z bodies (EXPEED 6: Z 5, Z fc, Z 50, Z 30 …) over USB. It reads the camera live,
shows the config block and the language flag at offset 16, lists the languages that flag exposes, and
lets you stage, commit or revert the change. **The firmware is never touched** — only one byte in the
settings block.

Pure Python, runs in a terminal on Linux, macOS and Windows.

## Highlights

- **No Zadig — we fixed that.** The original scripts made Windows users swap in a WinUSB driver with Zadig just to reach the camera — a clumsy, error-prone step. nzlang talks to the camera through Windows' own WPD/MTP driver instead: just plug in, no Zadig, no WinUSB, no admin rights.
- **One cross-platform tool** — Windows uses the camera's native driver, Linux/macOS use libusb; the transport is auto-selected.
- **Safe by design** — preview the change before anything is written; `Commit`/`Revert` are guarded by a confirm dialog *and* `--allow-commit`; read a backup first; the app detects a camera that is off/asleep and flags a low battery.
- **Firmware untouched** — only one byte in the settings block changes. No flashing, no signature bypass.
- **Installable** — `pip install nzlang`, then run `nzlang`.

## Preview

The whole flow, from the TUI's `--demo` mode.

**1 · Locked (before)** — only Chinese + English:

![locked](https://raw.githubusercontent.com/loglux/NikonZLanguageUnlock/v1.0.3/docs/preview/shot-locked.png)

**2 · Staged (preview)** — flag staged, full list shown, nothing written yet:

![staged](https://raw.githubusercontent.com/loglux/NikonZLanguageUnlock/v1.0.3/docs/preview/shot-staged.png)

**3 · Unlocked (after)** — committed; the full language set is active:

![unlocked](https://raw.githubusercontent.com/loglux/NikonZLanguageUnlock/v1.0.3/docs/preview/shot-unlocked.png)

## How it works

- Talks to the camera over **PTP**. On **Windows** it uses the camera's **native driver (WPD)** —
  just plug in, no Zadig; on **Linux/macOS** it uses **libusb** (pyusb). The right transport is
  picked automatically. Nothing about the camera is hardcoded; model, firmware and flag are read
  every refresh, and the tool tells you if the camera is simply off/asleep.
- The flag at config-block offset 16 is the switch: `0x00` exposes only Chinese + English, `0x01`
  exposes the full set the firmware actually carries — about 26 languages (European,
  Cyrillic, Japanese/Chinese/Thai, Arabic; not Korean or Hebrew), as decoded from the Z 50 image.
- `Enable` stages the flag without saving (preview in the menu); `Commit` writes it permanently;
  `Revert` restores the locked set. `Commit`/`Revert` ask for confirmation and need `--allow-commit`.

## Install & run

```sh
pipx install nzlang                                                # from PyPI
pipx install git+https://github.com/loglux/NikonZLanguageUnlock    # or straight from source
```

then:

```sh
nzlang                 # read the camera
nzlang --allow-commit  # also permit Commit / Revert writes
```

**From a clone, one command** (first run makes a venv, installs the package, and launches):

- Windows: double-click **`run.bat`**
- Linux / macOS: **`./run.sh`**

Preview without a camera: `nzlang --demo --state unlocked` (states: locked, staged, unlocked,
asleep, notfound). On Windows it uses the camera's native driver — just plug in and switch the camera
on, no Zadig. Linux/macOS use libusb.

## Controls

Function keys (work on any keyboard layout): **F1** Info · **F2** Read backup · **F3** Enable ·
**F4** Commit · **F6** Revert · **F5** Refresh · **F10** Quit — or click the on-screen buttons.

## Quality

```sh
python check.py        # ruff + pytest
```

Install the dev tools with `pip install -e .[dev]`. Tests cover the pure data logic in
`nzlang/z50data.py`.

## Layout

```
nzlang/tui.py          Textual terminal UI (the `nzlang` command)
nzlang/backend.py      picks the transport (WPD on Windows, USB elsewhere)
nzlang/wpd.py          Windows native-driver (WPD/MTP) transport (MIT; see THIRD_PARTY_NOTICES.md)
nzlang/unlock.py       USB (libusb) PTP backend (MIT; see THIRD_PARTY_NOTICES.md)
nzlang/z50data.py      shared data: flag -> language set (reads languages.json)
nzlang/languages.json  the one language list, shared by everything
tests/                 pytest for z50data
pyproject.toml         package metadata, dependencies, the `nzlang` command
run.bat / run.sh       make a venv, install the package, and launch
check.py               ruff + pytest
```

## Credits

`nzlang/unlock.py` is based on `unlock.py` from
[PuzzleFF/nikon-z-region-unlock](https://github.com/PuzzleFF/nikon-z-region-unlock) (MIT) — reworked
here into a cleaned, English-only version. That project implements the method from
[summershrimp/NikonUnlock](https://github.com/summershrimp/NikonUnlock). Full licence and attribution
are in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

## Safety

- The firmware is never flashed; only the one byte at offset 16 changes.
- Read a backup before committing. The read is masked, so `backup.bin` is for comparison, not a full
  restore image.
- Commit / Revert increment the camera's write counter at `0x1FFF8`.
- While connected in MTP mode the operating system keeps the camera awake, so it does not time out
  during the procedure; the tool still detects and reports a camera that is switched off.
- The camera is powered over USB while connected, so the battery is rarely a concern during the
  ~1-second write; the tool shows the level and only flags it when very low.
- Modifying camera configuration is at your own risk.
