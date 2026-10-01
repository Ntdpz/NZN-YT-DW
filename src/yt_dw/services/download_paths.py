"""Use the OS Downloads location while retaining explicit user choices."""
from pathlib import Path
import os
from PySide6.QtCore import QStandardPaths


def default_download_folder() -> str:
    location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
    return str(Path(location)) if location else str(Path.home() / "Downloads")


def resolve_download_folder(settings: dict, app_root: Path) -> tuple[str, bool]:
    saved = settings.get("folder")
    saved = saved if isinstance(saved, str) and saved.strip() else ""
    default = settings.get("folder_is_default")
    if not isinstance(default, bool):
        legacy = os.path.normcase(os.path.abspath(str(app_root / "Downloads")))
        default = not saved or os.path.normcase(os.path.abspath(saved)) == legacy
    if default or not saved:
        return default_download_folder(), True
    return saved, False
