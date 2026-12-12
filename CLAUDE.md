# NikonZLanguageUnlock

## What this is
A cross-platform Python terminal app (Textual) that unlocks the full menu-language list on China-region
Nikon Z bodies (EXPEED 6) over USB/PTP. No firmware is flashed — only the language flag at config-block
offset 16. Self-contained: its own `.venv`, its own PTP backend.

## Layout
- `app/unlock-tui.py` — the Textual UI. Calls `backend.*` only. Device I/O runs in worker threads
  (`@work(thread=True)`). Has `--demo`/`--screenshot` modes; states include `asleep`.
- `app/backend.py` — transport selection + uniform API (`read_status`, `apply_flag`, `save_backup`,
  `backend_name`). Prefers WPD on Windows, falls back to USB. The only module the UI imports for I/O.
- `app/wpd.py` — Windows native-driver transport (WPD/MTP via comtypes); no WinUSB/Zadig. `WpdCamera`
  ported from summershrimp/NikonUnlock (MIT, see `THIRD_PARTY_NOTICES.md`); ops mirror `unlock.py`.
  A denied service-mode entry (0x200F) is reported as "camera off/asleep".
- `app/unlock.py` — USB/libusb PTP backend (find_camera, Camera, read_config, write_flag, commit, …).
  Based on PuzzleFF/nikon-z-region-unlock (MIT), cleaned English-only; see `THIRD_PARTY_NOTICES.md`.
- `app/z50data.py` — shared pure logic: `language_set(flag, staged)`, constants. Reads
  `app/languages.json`.
- `app/languages.json` — the one language list (locked / full). Single source of truth.
- `tests/test_z50data.py` — pytest for the pure logic.
- `check.py` — ruff + pytest. `run.bat` / `run.sh` — bootstrap the venv and launch.

## Conventions
- New pure logic goes in `z50data.py` with a pytest; the UI stays a thin shell over it.
- The language list lives only in `languages.json` — never hardcode it elsewhere.
- Commit/Revert must stay guarded: confirm dialog **and** `--allow-commit`.
- Run `python check.py` before calling a change done (ruff clean + tests pass).
- Keep stdout of `unlock.py` machine-readable; diagnostics go to stderr.

## Backend facts (confirmed by research)
Config block 131068 bytes (0x1FFFC); language flag at offset 16 (0x00 locked, 0x01 unlocked); write
counter at 0x1FFF8. Flag 1 exposes the full European/Asian/Arabic/Hebrew set. Confirmed on Z 50 V2.60;
upstream tested Z 5 and Z fc.
