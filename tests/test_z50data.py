import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import z50data  # noqa: E402


def test_locked_set():
    assert z50data.language_set(0) == z50data.LANG_LOCKED
    assert "English" in z50data.language_set(0)
    assert "Russian" not in z50data.language_set(0)


def test_full_set():
    full = z50data.language_set(1)
    assert len(full) > 20
    assert "Russian" in full
    assert "Hebrew" in full


def test_staged_counts_as_unlocked():
    assert z50data.language_set(0, staged=True) == z50data.LANG_FULL


def test_locked_is_subset_of_full():
    assert set(z50data.LANG_LOCKED) <= set(z50data.LANG_FULL)


def test_constants():
    assert z50data.BLOCK_SIZE == 131068
    assert z50data.FLAG_OFFSET == 16
