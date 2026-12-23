from pathlib import Path
from struct import pack

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

app = QGuiApplication([])
root = Path(__file__).resolve().parents[2]
renderer = QSvgRenderer(str(root / "assets" / "ui" / "icon.svg"))
if not renderer.isValid():
    raise ValueError("Could not load the SVG logo")

# Render each frame from the vector so Windows can use a native-size image.
sizes = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)
directory = bytearray(pack("<HHH", 0, 1, len(sizes)))
frames = bytearray()
for size in sizes:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()

    buffer = QBuffer()
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly) or not image.save(buffer, "PNG"):
        raise OSError(f"Could not encode the {size}px icon frame")
    frame = bytes(buffer.data())
    offset = 6 + 16 * len(sizes) + len(frames)
    dimension = size % 256  # ICO encodes 256px with a zero byte.
    directory.extend(pack("<BBBBHHII", dimension, dimension, 0, 0, 1, 32, len(frame), offset))
    frames.extend(frame)

(root / "assets" / "ui" / "app.ico").write_bytes(directory + frames)
