"""Development and PyInstaller entry point; application code lives in src/yt_dw."""
from pathlib import Path
import sys

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from yt_dw.app import main

if __name__ == "__main__":
    sys.exit(main())
