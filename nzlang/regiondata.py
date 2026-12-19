"""Region (destination) decoding for Nikon Z cameras — informational only.

The camera stores a 1-byte region/destination code (a separate NVRAM setting,
read over the service channel with sub-command 0xF006). When the language flag
(config offset 16) is 0 the camera shows only that region's language set; when it
is 1 it shows every language and the region is ignored.

These tables were reverse-engineered from the Nikon Z 50 (C 2.60) firmware:
  * REGION_LANGS  — region code -> the language IDs that region allows
  * LANG_NAMES    — language ID -> (display name, confirmed?)
  * REGION_NAMES  — region code -> (market name, confirmed?)

The language-ID numbering is Nikon's global alphabetical order (shared across
models). IDs 0-23 are confirmed against the real Z 50 menu order (31 languages,
read off the camera) plus region semantics; 30/29 by region 1/0 (a real mainland
camera reports region 1 = {English, 简体}, so 30 = 简体 and 29 = 繁體).
The remaining Asian IDs are not yet pinned and fall through to "langID N". Pure
data + helpers, no I/O.
"""
from __future__ import annotations

# language ID -> (name, confirmed). langID = 0-based position in Nikon's global
# alphabetical language list. IDs 0-23 confirmed against the real Z 50 menu order
# (Български is first, which is why English lands on 4) plus region semantics;
# 30/29 confirmed by region 1/0 (mainland China / Taiwan-HK). The Asian IDs 24,26,27,28,32,35
# (Hindi / 日本語 / 한글 / فارسی / ภาษาไทย + a global-only entry) are not yet pinned —
# the global list inserts ~5 non-Z50 languages between Arabic and Chinese — so they
# fall through to "langID N" and read as tentative.
LANG_NAMES: dict[int, tuple[str, bool]] = {
    0: ("Български", True), 1: ("Čeština", True), 2: ("Dansk", True), 3: ("Deutsch", True),
    4: ("English", True), 5: ("Español", True), 6: ("Ελληνικά", True), 7: ("Français", True),
    8: ("Indonesia", True), 9: ("Italiano", True), 10: ("Magyar", True), 11: ("Nederlands", True),
    12: ("Norsk", True), 13: ("Polski", True), 14: ("Português (BR)", True),
    15: ("Português (PT)", True), 16: ("Русский", True), 17: ("Română", True),
    18: ("Srpski", True), 19: ("Suomi", True), 20: ("Svenska", True), 21: ("Türkçe", True),
    22: ("Українська", True), 23: ("عربي", True),
    # Swapped after reading a real mainland-China Z 50: it reports region 1, whose
    # locked set is {4, 30}, so langID 30 is 简体 (and 29, region 0, is 繁體).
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

# region code -> (market name, confirmed)
REGION_NAMES: dict[int, tuple[str, bool]] = {
    0: ("Тайвань / Гонконг", True),
    1: ("Китай (материк)", True),
    2: ("Америки", True),
    3: ("Америки", True),
    4: ("Европа", True),
    5: ("Азия", True),
    6: ("Азия", True),
    7: ("Азия", True),
    8: ("Индия?", False),
    9: ("Азия (узкий)", False),
    10: ("Африка?", False),
}

# Models whose firmware uses these Z 50-derived tables (EXPEED 6, legacy scheme).
# The newer bodies (Zf, Z5II, Z50II, Z6III, ZR) use a different firmware scheme and
# are NOT asserted — only the lock state is shown for them.
_SUPPORTED = {"Z50", "Z5", "ZFC", "Z30", "Z6", "Z6II", "Z7", "Z7II"}
_NEWER = {"ZR", "ZF", "Z5II", "Z50II", "Z6III", "Z8", "Z9"}


def _norm(model: str | None) -> str:
    return (model or "").upper().replace("NIKON", "").replace(" ", "").replace("_", "").strip()


def is_supported_model(model: str | None) -> bool:
    """True if the region tables apply to this model (verified on the Z 50; the rest
    of the EXPEED 6 family shares the global numbering). Unknown/newer -> False."""
    m = _norm(model)
    if m in _NEWER:
        return False
    return m in _SUPPORTED


def lang_name(lang_id: int) -> tuple[str, bool]:
    """(display name, confirmed) for a language ID; unknown -> ('langID N', False)."""
    return LANG_NAMES.get(lang_id, (f"langID {lang_id}", False))


def region_language_names(region: int) -> list[str] | None:
    """The region's native language set, as display names (uncertain ones get '?').
    None if the region code is unknown."""
    ids = REGION_LANGS.get(region)
    if ids is None:
        return None
    out = []
    for lid in ids:
        name, ok = lang_name(lid)
        out.append(name if ok else f"{name}?")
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
        note = "регион не прочитан (камера не ответила на 0xF006)"
        return {"unlocked": unlocked, "supported": supported, "region": None,
                "market": None, "languages": None, "note": note}

    if supported:
        market = region_market(region)
        if unlocked:
            note = "разблокировано — показываются все языки; регион не влияет"
        else:
            languages = region_language_names(region)
            if languages is None:
                note = f"регион {region}: набор языков неизвестен"
    else:
        note = ("модель не из проверенного списка — таблица регионов "
                "(по Z 50) для неё не подтверждена; показан только сырой код")

    return {"unlocked": unlocked, "supported": supported, "region": region,
            "market": market, "languages": languages, "note": note}
