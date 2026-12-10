"""Resolve the reporting time zone without a database for UTC."""
from datetime import timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def report_timezone(name):
    if name == 'UTC':
        return timezone.utc
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(
            f'Time zone {name!r} is unavailable. Check the IANA zone name, install tzdata '
            'in this Python environment, or use --tz UTC.'
        ) from exc
