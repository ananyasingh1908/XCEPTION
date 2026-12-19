"""Download the official pretrained YAMNet TFLite model and AudioSet class map.

This script never generates fake model files. It downloads the official class map CSV
from Google's TensorFlow models repository and explains how to fetch the real ``.tflite``
artifact from Kaggle Models / TensorFlow Hub (or downloads it directly when URL is reachable).
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

CLASS_MAP_URL = (
    "https://raw.githubusercontent.com/tensorflow/models/master/"
    "research/audioset/yamnet/yamnet_class_map.csv"
)

YAMNET_TFLITE_URL = (
    "https://tfhub.dev/google/lite-model/yamnet/tflite/1?lite-format=tflite"
)


def download_file(url: str, dest: Path) -> None:
    """Download ``url`` to ``dest`` atomically."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    print(f"Downloading {url} -> {dest}")
    urllib.request.urlretrieve(url, tmp_path)
    tmp_path.replace(dest)
    size_kb = dest.stat().st_size / 1024.0
    print(f"Saved {dest} ({size_kb:.1f} KB)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Download real pretrained YAMNet model files.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("./models"),
        help="Directory to save yamnet.tflite and yamnet_class_map.csv",
    )
    args = parser.parse_args()

    output_dir: Path = args.output_dir
    class_map_dest = output_dir / "yamnet_class_map.csv"
    model_dest = output_dir / "yamnet.tflite"

    try:
        download_file(CLASS_MAP_URL, class_map_dest)
    except Exception as exc:
        print(f"ERROR downloading class map: {exc}", file=sys.stderr)
        return 1

    try:
        download_file(YAMNET_TFLITE_URL, model_dest)
    except Exception as exc:
        print(
            f"NOTE: Direct TF Hub download failed ({exc}).\n"
            "Please download the real pretrained YAMNet TFLite model manually from:\n"
            "  https://www.kaggle.com/models/google/yamnet/tfLite/tflite\n"
            f"and place it at: {model_dest.resolve()}",
            file=sys.stderr,
        )
        return 2

    print("Done. YAMNet model and class map are ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
