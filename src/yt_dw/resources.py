"""Separate persistent state, packaged resources, and development dependencies."""
from pathlib import Path
import sys
from yt_dw.services.platform import data_directory

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FROZEN = bool(getattr(sys, "frozen", False))
ROOT = Path(sys.executable).parent if FROZEN else PROJECT_ROOT
RESOURCE = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT / "assets"))
VENDOR_TOOLS = PROJECT_ROOT / "vendor" / "tools"
DATA = data_directory(ROOT)
if sys.platform == "darwin":
    VENDOR_TOOLS = PROJECT_ROOT / "vendor" / "macos" / "arm64" / "tools"
