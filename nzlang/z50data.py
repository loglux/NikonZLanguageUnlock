"""Shared data for the Nikon Z50 Language Unlock tools.

The menu-language lists live in languages.json (one source of truth) so the TUI and
any other front-end stay in step. The `full` list is the set decoded from the Z 50
firmware's own language table, so it reflects what the camera really exposes; it can
vary slightly by model/region. Pure, no I/O beyond reading that file once.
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


def parse_device_info(data: bytes) -> dict:
    """Parse a PTP GetDeviceInfo dataset into {manufacturer, model, version, serial}.

    Returns an empty dict if the buffer is too short. Pure; works for data read
    over either transport (USB or WPD).
    """
    import struct

    if not data or len(data) < 12:
        return {}
    pos = 0

    def take(n: int) -> bytes:
        nonlocal pos
        chunk = data[pos:pos + n]
        pos += n
        return chunk

    def text() -> str:
        n = take(1)[0] if pos < len(data) else 0
        return take(n * 2).decode("utf-16-le", "replace").rstrip("\x00") if n else ""

    take(8)          # StandardVersion, VendorExtensionID, VendorExtensionVersion
    text()           # VendorExtensionDesc
    take(2)          # FunctionalMode
    for _ in range(5):  # Operations, Events, DeviceProps, Capture/Playback formats
        n = struct.unpack("<I", take(4))[0]
        take(n * 2)
    keys = ("manufacturer", "model", "version", "serial")
    return dict(zip(keys, (text() for _ in keys), strict=False))
