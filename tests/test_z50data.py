from nzlang import z50data


def test_locked_set():
    assert z50data.language_set(0) == z50data.LANG_LOCKED
    assert "English" in z50data.language_set(0)
    assert "Русский" not in z50data.language_set(0)


def test_full_set():
    # The real Z 50 menu (read off the camera) shows 31 languages, endonyms.
    full = z50data.language_set(1)
    assert len(full) == 31
    assert "English" in full
    assert "Русский" in full
    assert "Українська" in full
    assert "Български" in full      # confirmed on the camera (first in the list)
    assert "Srpski" in full
    assert "한글" in full            # Korean IS present (earlier 26-list was wrong)
    assert full[0] == "Български"   # alphabetical order, Bulgarian first


def test_staged_counts_as_unlocked():
    assert z50data.language_set(0, staged=True) == z50data.LANG_FULL


def test_locked_is_subset_of_full():
    assert set(z50data.LANG_LOCKED) <= set(z50data.LANG_FULL)


def test_constants():
    assert z50data.BLOCK_SIZE == 131068
    assert z50data.FLAG_OFFSET == 16
