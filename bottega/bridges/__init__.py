"""Objects exposed to the interface through QWebChannel.

Each module has a ``create(context) -> QObject`` factory. The application calls them in the
order below, so a factory may use the bridges created before it. The module owns the wiring of
its own classes: replace the body of ``create`` without touching ``app.py``.
"""

from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget


@dataclass
class Context:
    data_dir: Path
    view: QWidget
    bridges: dict[str, QObject] = field(default_factory=dict)
