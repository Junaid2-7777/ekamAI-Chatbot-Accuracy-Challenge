"""Elapsed time from two comparable event timestamps."""

from datetime import UTC, datetime

from support.evidence import Missing, require


def minutes(start, end):
    try:
        require(len(str(start)) > 10 and len(str(end)) > 10)
        a = datetime.fromisoformat(str(start))
        b = datetime.fromisoformat(str(end))
    except (ValueError, TypeError):
        raise Missing() from None
    require(bool(a.tzinfo) == bool(b.tzinfo))
    if a.tzinfo:
        a = a.astimezone(UTC)
        b = b.astimezone(UTC)
    d = b - a
    require(not d.microseconds and d.seconds % 60 == 0)
    return d.days * 1440 + d.seconds // 60


def interval(delta):
    h, m = divmod(abs(delta), 60)
    parts = []
    if h:
        parts.append(f"{h} hour" + ("s" if h != 1 else ""))
    if m or not h:
        parts.append(f"{m} minute" + ("s" if m != 1 else ""))
    return " ".join(parts)


def punctuality(planned, actual):
    duration = minutes(planned, actual)
    if duration == 0:
        return "on time"
    return interval(duration) + (" late" if duration > 0 else " early")
