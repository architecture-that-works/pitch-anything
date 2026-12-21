"""Retired style names: each one and the built-in style that replaced it."""

from collections.abc import Mapping

# Each retired style name and the style that replaced it (design system 1.5.0's names). A deck
# naming one fails the check (src/deck/check.py); the name stays reserved even if a pack sets it.
RETIRED_STYLES: Mapping[str, str] = {
    "atw-night": "atw-deep-water",
    "atw-chartroom": "atw-chart-room",
}
