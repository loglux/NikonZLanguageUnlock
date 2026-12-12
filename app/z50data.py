"""Shared data for the Nikon Z50 Language Unlock tools.

The menu-language lists live in languages.json (one source of truth) so the TUI and
any other front-end stay in step. Pure, no I/O beyond reading that file once.
"""
from __future__ import annotations

import json
from pathlib import Path

BLOCK_SIZE = 131068          # 0x1FFFC
FLAG_OFFSET = 16
COUNTER_OFFSET = 0x1FFF8

_DATA = json.loads((Path(__file__).resolve().parent / "languages.json").read_text("utf-8"))
LANG_LOCKED: list[str] = _DATA["locked"]
LANG_FULL: list[str] = _DATA["full"]


def language_set(flag: int, staged: bool = False) -> list[str]:
    """Languages the flag exposes: the full set when unlocked (flag 1) or staged."""
    return LANG_FULL if (flag == 1 or staged) else LANG_LOCKED
