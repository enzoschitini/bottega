"""Writes bottega/ui/logo.ico (16 to 256 px) from prototipo/logo-4k.png.

Run from the project root: ``uv run python scripts/make_icon.py``. Uses only Qt.
"""

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QImage

ROOT = Path(__file__).resolve().parent.parent
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def png(image: QImage, size: int) -> bytes:
    scaled = image.scaled(size, size, Qt.AspectRatioMode.IgnoreAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert scaled.save(buffer, "PNG")
    return bytes(data)


def main() -> None:
    image = QImage(str(ROOT / "prototipo" / "logo-4k.png"))
    assert not image.isNull() and image.width() == image.height()
    images = [png(image, size) for size in SIZES]
    # ICO: a header, one 16-byte entry per size, then the PNG files. 0 stands for 256.
    offset = 6 + 16 * len(SIZES)
    entries = b""
    for size, data in zip(SIZES, images):
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    target = ROOT / "bottega" / "ui" / "logo.ico"
    target.write_bytes(struct.pack("<HHH", 0, 1, len(SIZES)) + entries + b"".join(images))
    print(f"{target} ({target.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
