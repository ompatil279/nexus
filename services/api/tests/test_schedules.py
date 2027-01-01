from datetime import UTC, datetime

import pytest

from nexus.schedules import upcoming


def test_kolkata():
    next_at = upcoming(
        "0 0 * * *", "Asia/Kolkata", datetime(2026, 12, 31, 18, 29, tzinfo=UTC)
    )
    assert next_at[0].isoformat() == "2027-01-01T00:00:00+05:30"
    assert next_at[0].astimezone(UTC).hour == 18
    assert len(next_at) == 3


def test_gap_and_fold():
    spring = upcoming(
        "30 2 * * *", "America/New_York", datetime(2026, 3, 7, tzinfo=UTC)
    )
    assert [d.day for d in spring] == [7, 9, 10]
    autumn = upcoming(
        "30 1 * * *", "America/New_York", datetime(2026, 11, 1, tzinfo=UTC)
    )
    assert [d.day for d in autumn] == [1, 2, 3]
    assert autumn[0].isoformat().endswith("-04:00")
    assert autumn[1].isoformat().endswith("-05:00")


@pytest.mark.parametrize(
    "expr", ["* * * * * *", "30 25 * * *", "0 0 31 2 *", "*/0 * * * *", "R * * * *"]
)
def test_invalid(expr):
    with pytest.raises(ValueError):
        upcoming(expr, "UTC", datetime.now(UTC))
