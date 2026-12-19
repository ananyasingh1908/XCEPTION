"""YAMNet AudioSet distress and suppressor label definitions and CSV loader."""

from __future__ import annotations

import csv
from pathlib import Path

# Official AudioSet display_name labels relevant to vocal distress.
PRIMARY_DISTRESS_LABELS: dict[str, float] = {
    "Screaming": 1.0,
    "Crying, sobbing": 0.95,
    "Wail, moan": 0.9,
    "Shout": 0.85,
    "Yell": 0.85,
    "Groan": 0.8,
    "Whimper": 0.8,
}

SECONDARY_DISTRESS_LABELS: dict[str, float] = {
    "Bellow": 0.5,
    "Whoop": 0.35,
    "Sigh": 0.35,
    "Gasp": 0.55,
    "Grunt": 0.4,
    "Pant": 0.35,
}

# Non-distress cues used to reduce false positives (TV, radio, casual chat, laughter).
SUPPRESSOR_LABELS: dict[str, float] = {
    "Speech": 0.4,
    "Music": 0.65,
    "Singing": 0.65,
    "Television": 0.6,
    "Laughter": 0.7,
    "Chuckle, chortle": 0.5,
    "Giggle": 0.5,
}


def load_yamnet_class_map(csv_path: str | Path) -> list[str]:
    """Load ordered AudioSet ``display_name`` list from ``yamnet_class_map.csv``."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(
            f"YAMNet class map not found at {path}. "
            "Run: python scripts/download_yamnet.py"
        )

    indexed: list[tuple[int, str]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "index" not in reader.fieldnames or "display_name" not in reader.fieldnames:
            raise ValueError(
                f"Invalid YAMNet class map format in {path}; expected columns 'index' and 'display_name'."
            )
        for row in reader:
            indexed.append((int(row["index"]), row["display_name"].strip()))

    indexed.sort(key=lambda item: item[0])
    return [name for _, name in indexed]
