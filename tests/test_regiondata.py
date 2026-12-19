"""Tests for the region/destination decoding tables and resolver."""
from nzlang import regiondata


def test_region1_is_china_simplified():
    # A real mainland Z 50 reports region 1: {English, 简体}.
    assert regiondata.region_market(1).startswith("China")
    langs = regiondata.region_language_names(1)
    assert langs is not None
    assert "English" in langs
    assert any("简体" in x for x in langs)  # Chinese (Simplified)


def test_region0_chinese_traditional():
    assert "Taiwan" in regiondata.region_market(0)
    langs = regiondata.region_language_names(0)
    assert langs is not None and "English" in langs
    assert any("繁體" in x for x in langs)


def test_confirmed_vs_tentative_names():
    assert regiondata.lang_name(4) == ("English", True)
    assert regiondata.lang_name(29)[0].startswith("中文")
    assert regiondata.lang_name(29)[1] is True
    assert regiondata.lang_name(24)[1] is False          # Asian late part: tentative
    assert regiondata.region_language_names(5)[0] == "English"


ASIAN_MENU_ORDER = ["हिन्दी", "日本語", "한글", "ภาษาไทย"]


def test_asian_languages_listed_by_name_in_menu_order():
    names = regiondata.region_language_names(5)
    assert names[-4:] == ASIAN_MENU_ORDER
    assert not any("langID" in n or n.endswith("?") for n in names)


def test_partial_asian_sets_say_how_many():
    four = ", ".join(ASIAN_MENU_ORDER)
    assert regiondata.region_language_names(8) == ["English", f"one of {four}"]
    assert regiondata.region_language_names(9) == ["English", f"two of {four}"]


def test_market_names_have_a_single_question_mark():
    for code in regiondata.REGION_NAMES:
        assert "??" not in regiondata.region_market(code)


def test_unknown_region_and_lang():
    assert regiondata.region_language_names(99) is None
    assert regiondata.region_market(99) is None
    assert regiondata.lang_name(250) == ("langID 250", False)


def test_supported_model():
    assert regiondata.is_supported_model("Z 50") is True
    assert regiondata.is_supported_model("Z 5") is True
    assert regiondata.is_supported_model("Z fc") is True       # must NOT be caught by "ZF"
    assert regiondata.is_supported_model("Z 30") is True
    assert regiondata.is_supported_model("ZR") is False
    assert regiondata.is_supported_model("Z R") is False
    assert regiondata.is_supported_model("Z 6III") is False    # newer scheme
    assert regiondata.is_supported_model("Z f") is False
    assert regiondata.is_supported_model(None) is False


def test_expeed_generation():
    assert regiondata.expeed_generation("Z 50") == "EXPEED 6"
    assert regiondata.expeed_generation("Z 7II") == "EXPEED 6"
    assert regiondata.expeed_generation("Z fc") == "EXPEED 6"
    assert regiondata.expeed_generation("ZR") == "EXPEED 7"
    assert regiondata.expeed_generation("Z 6III") == "EXPEED 7"
    assert regiondata.expeed_generation("Z 8") == "EXPEED 7"
    assert regiondata.expeed_generation("Totally Unknown") is None
    assert regiondata.expeed_generation(None) is None


def test_describe_locked_supported():
    d = regiondata.describe("Z 50", 0, 1)        # region 1 = mainland China
    assert d["supported"] is True
    assert d["unlocked"] is False
    assert d["market"].startswith("China")
    assert d["languages"] and "English" in d["languages"]


def test_describe_unlocked_supported():
    d = regiondata.describe("Z 50", 1, 0)
    assert d["unlocked"] is True
    assert d["languages"] is None            # full set shown elsewhere when unlocked


def test_describe_unsupported_model():
    d = regiondata.describe("ZR", 1, 3)
    assert d["supported"] is False
    assert d["unlocked"] is True
    assert d["languages"] is None            # mapping not asserted for unknown model
    assert d["region"] == 3


def test_describe_no_region_read():
    d = regiondata.describe("Z 50", 0, None)
    assert d["region"] is None
    assert d["note"]
