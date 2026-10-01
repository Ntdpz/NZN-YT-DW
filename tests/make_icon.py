from pathlib import Path
import sys
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

app = QGuiApplication([])
root = Path(__file__).resolve().parents[1]
renderer = QSvgRenderer(str(root / "ui" / "icon.svg"))
image = QImage(256, 256, QImage.Format.Format_ARGB32)
image.fill(Qt.GlobalColor.transparent)
painter = QPainter(image)
renderer.render(painter)
painter.end()
assert image.save(str(root / "ui" / "app.ico")), "Icon could not be written"
