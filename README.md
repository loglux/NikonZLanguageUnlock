# Nikon Z Language Unlock

A small **cross-platform terminal app** (Textual) that unlocks the full menu-language list on
region-locked Nikon Z bodies over USB. It is made for EXPEED 6 bodies such as the Z 50, and is
also confirmed on the EXPEED 7 Nikon ZR. A China-market Z 50, for example, offers only
English and Chinese; after the unlock it offers all 31 languages the firmware carries. It reads the
camera live, shows its region and which languages that region allows, lets you preview the change,
and only then writes it. **The firmware is never touched, and the camera's region stays as it
is:** only one byte in the settings block changes ([how it works](#how-it-works)).

Pure Python, runs in a terminal on Linux, macOS and Windows.

## Highlights

- **No Zadig — we fixed that.** The original scripts made Windows users swap in a WinUSB driver with Zadig just to reach the camera — a clumsy, error-prone step. nzlang talks to the camera through Windows' own WPD/MTP driver instead: just plug in, no Zadig, no WinUSB, no admin rights.
- **Shows the region.** The camera's region code is read live (for example `1 · China (mainland)`), with the languages that region allows while the camera is locked.
- **Safe by design** — preview the change before anything is written; `Unlock`/`Lock` are guarded by a confirm dialog *and* `--allow-commit`; read a backup first; the app detects a camera that is switched off and flags a low battery.
- **Follows the cable.** Switch the camera off or on, or pull the cable, and the screen updates by itself.
- **One cross-platform tool** — Windows uses the camera's native driver, Linux/macOS use libusb; the transport is auto-selected.
- **Firmware untouched** — only one byte in the settings block changes. No flashing, no signature bypass.
- **Installable** — `pip install nzlang`, then run `nzlang`.

## Preview

The whole flow, from the app's `--demo` mode.

**1 · Region-locked (before)** — a China-region Z 50: English and Chinese only:

![locked](https://raw.githubusercontent.com/loglux/NikonZLanguageUnlock/v1.1.0/docs/preview/shot-locked.png)

**2 · Preview** — all languages staged, nothing written yet:

![staged](https://raw.githubusercontent.com/loglux/NikonZLanguageUnlock/v1.1.0/docs/preview/shot-staged.png)

**3 · Unlocked (after)** — saved; every menu language is available:

![unlocked](https://raw.githubusercontent.com/loglux/NikonZLanguageUnlock/v1.1.0/docs/preview/shot-unlocked.png)

**The Languages tab** — the 31 menu languages, each in its own script:

![languages](https://raw.githubusercontent.com/loglux/NikonZLanguageUnlock/v1.1.0/docs/preview/shot-languages.png)

## Which cameras

- **Tested** on a Z 50 (China region, firmware 2.60): reading, preview, unlock and lock.
- **Same tables:** the region and language tables are byte-identical in the Z 50, Z 5, Z 6 and Z 7 II
  firmware images, so the region and language display applies to those EXPEED 6 bodies. The app
  shows the processor next to the model, for example `Z 50 (EXPEED 6)`.
- **Nikon ZR** (EXPEED 7): a user confirmed that the unlock works on a Japan-market ZR, firmware
  2.00, from macOS ([issue #1](https://github.com/loglux/NikonZLanguageUnlock/issues/1)).
- **Other EXPEED 7 bodies** (Z 8, Z 9, Z f, Z 6III, Z 50II, Z 5II) use a newer firmware format whose
  region tables have not been examined; the unlock itself has not been tested on them.

## How it works

### Two settings decide the menu languages

All 31 languages are built into the firmware; which of them the menu shows depends on two separate
settings:

- the **region code** (setting `0x36`), set for the market the camera was sold in;
- the **language byte** at offset 16 of the settings block: `0` means "the region's languages only",
  `1` means "every language".

On a region-locked camera the byte is `0`, so the region decides.

### The check in the firmware

Each menu language goes through one check in the firmware. Simplified from the disassembly of the
Z 50 firmware 2.60:

```
is_language_allowed(language):
    if language_byte == 1:                 # the byte nzlang changes
        return ALLOWED                     # every language; the region is not looked at
    region = region_code                   # setting 0x36
    if region > 10:
        return NOT_ALLOWED
    return language in region_table[region]    # the table below
```

The region tables are byte-identical in the Z 5, Z 6 and Z 7 II firmware, and the same byte unlocks
the EXPEED 7 Nikon ZR (see [Which cameras](#which-cameras)).

### What the unlock does

The unlock makes **every menu language available, whatever the camera's region**. After it, the
camera menu offers all 31:

Български, Čeština, Dansk, Deutsch, English, Español, Ελληνικά, Français, Indonesia, Italiano,
Magyar, Nederlands, Norsk, Polski, Português (BR), Português (PT), Русский, Română, Srpski, Suomi,
Svenska, Türkçe, Українська, عربي, 中文 (简体), 中文 (繁體), हिन्दी, 日本語, 한글, فارسی, ภาษาไทย.

**The region stays the same.** nzlang does not change it; it only reads it, to show it.

To do this, nzlang sets the language byte to `1`, so the check above allows every language without
looking at the region. A dump of the settings block before and after the unlock differs in exactly
two bytes: the language byte (`00` → `01`) and the camera's own write counter at `0x1FFF8`, which
goes up by one on every write.

The app has three buttons for this:

- **Preview** turns all languages on to try, without saving anything, so you can look at the camera
  menu first.
- **Unlock** saves it: all languages stay on.
- **Lock** undoes the unlock: the camera goes back to its region's languages.

Unlock and Lock write to the camera, so they ask you to confirm, and they work only when nzlang is
started with `--allow-commit`.

### Regions and their languages

While the byte is `0`, the region code picks one of these 11 tables. English is in every region.
Market names are worked out from each language set.

| Code | Market | Languages while locked |
|---|---|---|
| 0 | Taiwan / Hong Kong | English, 中文 (繁體) |
| 1 | China (mainland) | English, 中文 (简体) |
| 2, 3 | Americas | English, Español, Français, Português (BR) |
| 4 | Europe | Български, Čeština, Dansk, Deutsch, English, Español, Ελληνικά, Français, Italiano, Magyar, Nederlands, Norsk, Polski, Português (PT), Русский, Română, Srpski, Suomi, Svenska, Türkçe, Українська, عربي (22) |
| 5, 6, 7 | Asia | English, Français, Indonesia, Nederlands, Português (PT), عربي, فارسی, हिन्दी, 日本語, 한글, ภาษาไทย (11) |
| 8 | Asia | English + one of हिन्दी, 日本語, 한글, ภาษาไทย |
| 9 | Asia | English + two of हिन्दी, 日本語, 한글, ภาษาไทย |
| 10 | Africa | English, Français, Português (PT) |

For codes 8 and 9 it is not yet known which of those four Asian languages they hold; a camera from
such a region would settle it. After the unlock, every region gets all 31 languages.

### Talking to the camera

nzlang talks to the camera over **PTP**. On **Windows** it uses the camera's **native driver
(WPD)** — just plug in, no Zadig; on **Linux/macOS** it uses **libusb** (pyusb). The right transport
is picked automatically. Nothing about the camera is hardcoded: model, firmware, region and the
language byte are read on every refresh.

## Install & run

```sh
pipx install nzlang                                                # from PyPI
pipx install git+https://github.com/loglux/NikonZLanguageUnlock    # or straight from source
```

then:

```sh
nzlang                 # read the camera
nzlang --allow-commit  # also permit Unlock / Lock writes
nzlang --log           # also keep a log file (nzlang.log); the Details tab has the same switch
```

**From a clone, one command** (first run makes a venv, installs the package, and launches):

- Windows: double-click **`run.bat`**
- Linux / macOS: **`./run.sh`**

Preview without a camera: `nzlang --demo --state unlocked` (states: locked, staged, unlocked,
asleep, notfound). On Windows it uses the camera's native driver — just plug in and switch the camera
on, no Zadig. Linux/macOS use libusb.

## Controls

Four tabs: **Status**, **Languages**, **Details**, **Help**. Function keys (work on any keyboard
layout): **F1** Switch tab · **F2** Read backup · **F3** Preview · **F4** Unlock · **F6** Lock ·
**F5** Refresh · **F10** Quit — or click the on-screen buttons.

## Quality

```sh
python check.py        # ruff + pytest
```

Install the dev tools with `pip install -e .[dev]`. Tests cover the data logic, the region tables
and the connection watcher.

## Layout

```
nzlang/tui.py          Textual terminal UI (the `nzlang` command)
nzlang/backend.py      picks the transport (WPD on Windows, USB elsewhere)
nzlang/wpd.py          Windows native-driver (WPD/MTP) transport (MIT; see THIRD_PARTY_NOTICES.md)
nzlang/unlock.py       USB (libusb) PTP backend (MIT; see THIRD_PARTY_NOTICES.md)
nzlang/z50data.py      shared data: flag -> language set (reads languages.json)
nzlang/regiondata.py   region codes, languages per region, processor per model
nzlang/languages.json  the one language list, shared by everything
tests/                 pytest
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
- Read a backup before unlocking. The read is masked, so `backup.bin` is for comparison, not a full
  restore image.
- Every Unlock or Lock adds one to the camera's write counter at `0x1FFF8`; it never resets, so
  don't toggle for fun.
- While connected in MTP mode the operating system keeps the camera awake, so it does not time out
  during the procedure; the tool still detects and reports a camera that is switched off.
- The camera is powered over USB while connected, so the battery is rarely a concern during the
  ~1-second write; the tool shows the level and only flags it when very low.
- Modifying camera configuration is at your own risk.
