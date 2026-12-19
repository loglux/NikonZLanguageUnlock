"""Region (destination) decoding for Nikon Z cameras — informational only.

The camera stores a 1-byte region/destination code (a separate NVRAM setting,
read over the service channel with sub-command 0xF006). When the language flag
(config offset 16) is 0 the camera shows only that region's language set; when it
is 1 it shows every language and the region is ignored.

These tables were reverse-engineered from the Nikon Z 50 (C 2.60) firmware:
  * REGION_LANGS  — region code -> the language IDs that region allows
  * LANG_NAMES    — language ID -> (display name, confirmed?)
  * REGION_NAMES  — region code -> (market name, confirmed?)

The language-ID numbering is Nikon's global canonical key (the value stored on the
camera and matched in is_language_allowed), not the menu order. It was recovered
from the firmware's per-region allow-tables plus the on-camera anchor (region 1 =
mainland China = {English, 简体} => 30 = 简体). 27 of the 31 IDs are named; only the
four Asian IDs 24/26/27/28 = {हिन्दी, 日本語, 한글, ภาษาไทย} are left unordered (fall
through to "langID N") pending the menu list-builder. Pure data + helpers, no I/O.
"""
from __future__ import annotations

# language ID -> (name, confirmed). This is the *canonical* language key stored on
# the camera and compared in is_language_allowed (FUN_000b042c) against the per-region
# allow-tables — NOT the menu display order. It is Nikon's global alphabetical order:
# IDs 0-20 coincide with the Z 50 menu (Български..Svenska), then the global list
# inserts non-Z50 languages (IDs 21, 25, 31, 33, 34 — never seen in the region tables),
# which shifts the rest: 22=Türkçe, 23=Українська, 32=عربي, 35=فارسی, 29=繁體, 30=简体.
# Derived from the firmware region tables (region 4 = the 22 European langs, in order)
# + the on-camera anchor (region 1 = mainland China = {4, 30} => 30 = 简体).
# Still open: IDs 24/26/27/28 are the four Asian langs {हिन्दी, 日本語, 한글, ภาษาไทย},
# but their order among those IDs needs the menu list-builder; left tentative for now.
LANG_NAMES: dict[int, tuple[str, bool]] = {
    0: ("Български", True), 1: ("Čeština", True), 2: ("Dansk", True), 3: ("Deutsch", True),
    4: ("English", True), 5: ("Español", True), 6: ("Ελληνικά", True), 7: ("Français", True),
    8: ("Indonesia", True), 9: ("Italiano", True), 10: ("Magyar", True), 11: ("Nederlands", True),
    12: ("Norsk", True), 13: ("Polski", True), 14: ("Português (BR)", True),
    15: ("Português (PT)", True), 16: ("Русский", True), 17: ("Română", True),
    18: ("Srpski", True), 19: ("Suomi", True), 20: ("Svenska", True),
    22: ("Türkçe", True), 23: ("Українська", True), 32: ("عربي", True), 35: ("فارسی", True),
    # 30 = 简体 / 29 = 繁體: a real mainland Z 50 reports region 1 = {4, 30}, so 30 = 简体.
    29: ("中文(繁體)", True), 30: ("中文(简体)", True),
}

# region code -> allowed language IDs (locked set), decoded from the Z 50 firmware
REGION_LANGS: dict[int, tuple[int, ...]] = {
    0: (4, 29),
    1: (4, 30),
    2: (4, 5, 7, 14),
    3: (4, 5, 7, 14),
    4: (0, 1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 22, 23, 32),
    5: (4, 7, 8, 11, 15, 24, 26, 27, 28, 32, 35),
    6: (4, 7, 8, 11, 15, 24, 26, 27, 28, 32, 35),
    7: (4, 7, 8, 11, 15, 24, 26, 27, 28, 32, 35),
    8: (4, 28),
    9: (4, 26, 27),
    10: (4, 7, 15),
}

# region code -> (market name, confirmed). English: this is UI-facing data.
REGION_NAMES: dict[int, tuple[str, bool]] = {
    0: ("Taiwan / Hong Kong", True),
    1: ("China (mainland)", True),
    2: ("Americas", True),
    3: ("Americas", True),
    4: ("Europe", True),
    5: ("Asia", True),
    6: ("Asia", True),
    7: ("Asia", True),
    8: ("Asia", True),
    9: ("Asia", True),
    10: ("Africa", True),
}

# Nikon Z bodies by image-processor generation. The camera does not report its SoC,
# so we derive it from the model name. EXPEED 6 bodies share one firmware scheme and
# one region/language table — the region allow-tables are byte-identical in the
# decrypted Z 50, Z 5, Z 6 and Z 7II firmware (region 4's 22 IDs plus the per-region
# blocks match exactly) — so the canonical numbering applies to the whole EXPEED 6
# family. EXPEED 7 bodies use a newer, not-yet-decryptable scheme, so their tables are
# NOT asserted — only the lock state is shown for them.
_EXPEED6 = frozenset({"Z6", "Z7", "Z50", "Z5", "Z6II", "Z7II", "ZFC", "Z30"})
_EXPEED7 = frozenset({"Z9", "Z8", "ZF", "Z6III", "Z50II", "Z5II", "ZR"})
_SUPPORTED = _EXPEED6   # region tables verified for these
_NEWER = _EXPEED7


def _norm(model: str | None) -> str:
    return (model or "").upper().replace("NIKON", "").replace(" ", "").replace("_", "").strip()


def is_supported_model(model: str | None) -> bool:
    """True if the region tables apply to this model (verified on the Z 50; the rest
    of the EXPEED 6 family shares the global numbering). Unknown/newer -> False."""
    m = _norm(model)
    if m in _NEWER:
        return False
    return m in _SUPPORTED


def expeed_generation(model: str | None) -> str | None:
    """'EXPEED 6' / 'EXPEED 7' for a known Nikon Z body, else None. Derived from the
    model name — the camera does not report its processor over USB."""
    m = _norm(model)
    if m in _EXPEED6:
        return "EXPEED 6"
    if m in _EXPEED7:
        return "EXPEED 7"
    return None


def lang_name(lang_id: int) -> tuple[str, bool]:
    """(display name, confirmed) for a language ID; unknown -> ('langID N', False)."""
    return LANG_NAMES.get(lang_id, (f"langID {lang_id}", False))


# The four Asian IDs, and their names in camera-menu order. Which ID is which name is
# not known, so they are only ever shown together, by name, never one by one.
_ASIAN_IDS = frozenset({24, 26, 27, 28})
_ASIAN_NAMES = ("हिन्दी", "日本語", "한글", "ภาษาไทย")
_COUNT_WORDS = {1: "one", 2: "two", 3: "three"}


def region_language_names(region: int) -> list[str] | None:
    """The region's native language set, as display names. The four Asian languages
    are listed by name when a region has all of them; when it has only some, the entry
    says how many of them ('one of हिन्दी, 日本語, 한글, ภาษาไทย'). None if the region
    code is unknown."""
    ids = REGION_LANGS.get(region)
    if ids is None:
        return None
    out = []
    for lid in ids:
        if lid in _ASIAN_IDS:
            continue
        name, ok = lang_name(lid)
        out.append(name if ok else f"{name}?")
    asian = _ASIAN_IDS.intersection(ids)
    if len(asian) == len(_ASIAN_IDS):
        out.extend(_ASIAN_NAMES)
    elif asian:
        out.append(f"{_COUNT_WORDS[len(asian)]} of {', '.join(_ASIAN_NAMES)}")
    return out


def region_market(region: int) -> str | None:
    """Market name for a region code ('?' appended if not confirmed); None if unknown."""
    entry = REGION_NAMES.get(region)
    if entry is None:
        return None
    name, ok = entry
    return name if ok else f"{name}?"


def describe(model: str | None, flag: int | None, region: int | None) -> dict:
    """Build a display-ready description of region/lock state.

    Returns keys: unlocked(bool|None), supported(bool), region(int|None),
    market(str|None), languages(list[str]|None), note(str|None).
    `languages` is the locked region set when locked & supported, else None
    (when unlocked the full set is shown elsewhere).
    """
    supported = is_supported_model(model)
    unlocked = None if flag is None else (flag == 1)
    market = None
    languages = None
    note = None

    if region is None:
        note = "region not read (camera did not answer 0xF006)"
        return {"unlocked": unlocked, "supported": supported, "region": None,
                "market": None, "languages": None, "note": note}

    if supported:
        market = region_market(region)
        if unlocked:
            note = "all menu languages shown; region has no effect"
        else:
            languages = region_language_names(region)
            if languages is None:
                note = f"region {region}: language set not in tables"
    else:
        note = "language names not derived for this model; raw region code only"

    return {"unlocked": unlocked, "supported": supported, "region": region,
            "market": market, "languages": languages, "note": note}
