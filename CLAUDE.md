# NikonZLanguageUnlock

## What this is
A WinForms + PowerShell + Python GUI that drives the Nikon Z50 menu-language unlock as a step-by-step
wizard. Self-contained: its own PTP backend (`app/unlock.py`) and its own `.venv`. No firmware is
flashed - only the language flag at config-block offset 16.

## Layout
- `app/unlock-gui.ps1` - the GUI. Single source of style in the `$T`/`$F` tables; styled control
  factories (`New-Card`, `Add-Step`, `Set-Step`, `New-Button`). `-Demo`/`-Screenshot` like the sibling
  tools. Backend calls go through `Invoke-Unlock` to the project's own `.venv` python + `app/unlock.py`.
- `app/z50lib.ps1` - pure helpers (no WinForms/IO): `ConvertFrom-Z50Info`, `ConvertFrom-Z50Read`,
  `Get-Z50LanguageSet`. Keep logic that can be unit-tested here, not in the GUI.
- `tests/z50lib.Tests.ps1` - Pester tests for the pure helpers.
- `lint.ps1`, `PSScriptAnalyzerSettings.psd1`, `pyproject.toml` - quality gate.

## Conventions
- Never style a control ad-hoc; add to `$T`/`$F` or a factory.
- New pure logic goes in `z50lib.ps1` with a test; the GUI stays a thin shell over it.
- Commit/Revert must stay guarded (confirmation dialog + `-AllowCommit`).
- Run `lint.ps1` and `Invoke-Pester tests` before calling a change done.

## Backend facts (confirmed by research)
- Config block 131068 bytes (0x1FFFC); language flag at offset 16 (0x00 locked, 0x01 unlocked);
  write counter at 0x1FFF8. Flag 1 exposes the full European/Asian/Arabic/Hebrew set.
