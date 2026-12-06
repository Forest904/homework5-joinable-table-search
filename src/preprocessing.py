"""Conservative normalization shared by stored columns and future queries."""

from collections.abc import Iterable

NORMALIZATION_VERSION = "trim-case-sensitive-v1"


def normalize_value(value: str | None) -> str | None:
    """Keep whole, case-sensitive cell text; only null and trimmed blank disappear."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("Expected string or None; implicit numeric conversions are forbidden")
    value.encode("utf-8", errors="strict")
    return value.strip() or None


def normalize_values(values: Iterable[str | None]) -> frozenset[str]:
    """Represent a search column/query as distinct normalized whole values."""
    return frozenset(normalized for value in values
                     if (normalized := normalize_value(value)) is not None)
