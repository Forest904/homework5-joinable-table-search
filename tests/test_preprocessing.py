"""Manual expectations for the shared, conservative search normalization."""
import pytest

from src.data.preprocessing import normalize_value, normalize_values


def test_whole_values_case_and_literals_are_preserved():
    assert normalize_values([" New York ", "New York", "new york", "0", "NA", "-", "null", "001", "2026"]) == {
        "New York", "new york", "0", "NA", "-", "null", "001", "2026"}


def test_only_actual_nulls_and_blank_values_disappear():
    assert normalize_values([None, "", " \t\n", "\u00a0"]) == frozenset()
    assert normalize_value(" A\u00a0B ") == "A\u00a0B"


@pytest.mark.parametrize("value", [0, False, 1.5, [], {}])
def test_non_strings_are_not_coerced(value):
    with pytest.raises(TypeError):
        normalize_value(value)


def test_invalid_unicode_is_not_silently_removed():
    with pytest.raises(UnicodeEncodeError):
        normalize_value("\ud800")
