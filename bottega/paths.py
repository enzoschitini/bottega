"""Where the application reads its files and writes its data."""

import os
import sys
from pathlib import Path

UI_DIR = Path(__file__).resolve().parent / "ui"


def default_data_dir() -> Path:
    """``BOTTEGA_DATA_DIR`` if set; else ``data/`` beside the executable or in the project root."""
    override = os.environ.get("BOTTEGA_DATA_DIR")
    if override:
        return Path(override).resolve()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "data"
    return Path(__file__).resolve().parent.parent / "data"
