import os
from pathlib import Path
import pefile

root = Path(__file__).resolve().parents[1] / "dist" / "YT-DW" / "_internal"
search = [root, root / "PySide6", root / "shiboken6", Path(os.environ["WINDIR"]) / "System32"]
for name in ("PySide6/QtCore.pyd", "PySide6/Qt6Core.dll", "shiboken6/Shiboken.pyd", "ucrtbase.dll"):
    target = root / name
    if not target.is_file():
        continue
    pe = pefile.PE(str(target))
    for library in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
        dll = library.dll.decode()
        candidate = next((folder / dll for folder in search if (folder / dll).is_file()), None)
        if not candidate or dll.lower().startswith("api-ms-"):
            continue
        imported = pefile.PE(str(candidate))
        exported = {entry.name for entry in getattr(getattr(imported, "DIRECTORY_ENTRY_EXPORT", None), "symbols", [])}
        missing = [item.name for item in library.imports if item.name and item.name not in exported]
        if missing:
            print(target.name, "->", candidate, "MISSING", missing[:10])
