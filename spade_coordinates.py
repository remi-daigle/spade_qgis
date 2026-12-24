"""
SPADE coordinate parsing.

Supports decimal degrees and degrees/minutes/seconds.
Coordinates are interpreted as WGS84 (EPSG:4326).
"""

import re


def parse_coordinate(text, is_latitude):
    """Parse one decimal or DMS coordinate."""

    text = text.strip().upper()

    if not text:
        raise ValueError("Coordinate is empty.")

    # Decimal degrees
    try:
        value = float(text)
    except ValueError:
        value = None

    if value is not None:
        limit = 90 if is_latitude else 180

        if not -limit <= value <= limit:
            raise ValueError("Coordinate outside valid range.")

        return value

    # Degrees, minutes, seconds
    pattern = (
        r"^\s*(\d+(?:\.\d+)?)"
        r"[°\s]+"
        r"(\d+(?:\.\d+)?)"
        r"['\s]+"
        r"(\d+(?:\.\d+)?)"
        r'["\s]*'
        r"([NSEW])?\s*$"
    )

    match = re.match(pattern, text)

    if not match:
        raise ValueError(f"Unrecognized coordinate format: {text}")

    degrees, minutes, seconds = map(float, match.group(1, 2, 3))

    hemisphere = match.group(4)

    if minutes >= 60 or seconds >= 60:
        raise ValueError("Minutes and seconds must be below 60.")

    value = degrees + minutes / 60 + seconds / 3600

    if hemisphere in ("S", "W"):
        value = -value

    limit = 90 if is_latitude else 180

    if not -limit <= value <= limit:
        raise ValueError("Coordinate outside valid range.")

    return value


def parse_lat_lon(latitude, longitude):
    """Return latitude and longitude as decimal degrees."""

    lat = parse_coordinate(latitude, True)
    lon = parse_coordinate(longitude, False)

    return lat, lon
