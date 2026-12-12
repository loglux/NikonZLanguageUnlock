# Nikon Z50 Language Unlock (GUI)

A small WinForms + PowerShell + Python desktop tool that walks the Nikon Z50 menu-language unlock
as a step-by-step wizard: it reads the camera live over USB (PTP), shows the config block and the
language flag at offset 16, lists which menu languages that flag exposes, and lets you stage,
commit or revert the change. **The firmware is never touched** - only one byte in the settings block.

The project is self-contained: it ships its own PTP backend (`app/unlock.py`, a cleaned English-only
rework of the upstream tool - see `THIRD_PARTY_NOTICES.md`) and its own Python venv. Nothing about the
camera is hardcoded; the model, firmware and flag are read every refresh.

## Preview

Rendered from the GUI's `-Demo` mode (no camera needed).

| Locked (China region) | Staged (preview) | Unlocked (full set) |
| --- | --- | --- |
| ![locked](docs/preview/locked.png) | ![staged](docs/preview/staged.png) | ![unlocked](docs/preview/unlocked.png) |

## What it shows

- **Analysis** - a live checklist: camera connected -> model/firmware -> config block read ->
  language flag -> backup saved, each with a status glyph.
- **Config block** - block size (131068 bytes), flag [offset 16] (0x00 locked / 0x01 unlocked),
  and the write counter.
- **Menu languages** - the set the current flag exposes (Chinese + English when locked; the full
  European/Asian/Arabic/Hebrew set when unlocked).

## Actions

| Button | What it does |
| --- | --- |
| Info | `unlock.py info` - model and firmware |
| Read backup | `unlock.py read` - saves the config block to `backup.bin` |
| Enable (stage) | `unlock.py enable` - stages flag 0x01 without saving (preview in the menu) |
| Commit | `unlock.py enable --commit` - writes it permanently (asks to confirm) |
| Revert | `unlock.py disable --commit` - restores the locked set (asks to confirm) |

Commit and Revert write to the camera. They always ask for confirmation, and a real write also
requires launching with `-AllowCommit`.

## Setup (once)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On Windows the camera must be bound to WinUSB with Zadig; on Linux/macOS libusb is enough.

## Run it

```powershell
# preview with sample data, no camera:
pwsh -NoProfile -File app\unlock-gui.ps1 -Demo -DemoState unlocked

# against a real camera:
pwsh -NoProfile -File app\unlock-gui.ps1
# to allow a real commit/revert:
pwsh -NoProfile -File app\unlock-gui.ps1 -AllowCommit
```

Render previews:

```powershell
app\unlock-gui.ps1 -Demo -DemoState locked   -Screenshot docs\preview\locked.png
app\unlock-gui.ps1 -Demo -DemoState unlocked -Screenshot docs\preview\unlocked.png
```

## Quality

- **Lint:** `pwsh -NoProfile -File lint.ps1` - PSScriptAnalyzer on the PowerShell and ruff on the
  Python (`app/unlock.py` and the helpers).
- **Tests:** `Invoke-Pester tests` - covers the pure helpers in `app/z50lib.ps1` (output parsing and
  the flag -> language-set mapping).

## Layout

```
app/unlock-gui.ps1   WinForms GUI (theme, checklist, cards, actions)
app/z50lib.ps1       pure helpers: parse unlock.py output, map flag -> languages
app/unlock.py        PTP backend (cleaned English-only rework; MIT, see THIRD_PARTY_NOTICES.md)
tests/               Pester tests for z50lib
docs/preview/        rendered screenshots
requirements.txt     pyusb, libusb-package  (install into .venv)
lint.ps1             PSScriptAnalyzer + ruff
```

## Safety

- The firmware is never flashed; only the one byte at offset 16 changes.
- Read a backup before committing. The read is masked, so `backup.bin` is for comparison,
  not a full restore image.
- Commit/Revert increment the camera's write counter at 0x1FFF8.
