"""OS boundary shared by the Windows and macOS application."""
from pathlib import Path
import os
import signal
import subprocess
import sys

FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def data_directory(app_root: Path, system=None, home=None) -> Path:
    if (system or sys.platform) == "darwin":
        return Path(home or Path.home()) / "Library" / "Application Support" / "YT-DW"
    # Preserve existing portable/installed Windows queue locations.
    return app_root / "data"


def windows_helper(name: str) -> str:
    import ctypes
    buffer = ctypes.create_unicode_buffer(32768)
    if not ctypes.windll.kernel32.GetWindowsDirectoryW(buffer, len(buffer)):
        raise OSError("Cannot locate Windows directory")
    return str(Path(buffer.value) / ("System32" if name == "taskkill.exe" else "") / name)


def reveal_command(path: Path, system=None) -> list[str] | None:
    system = system or sys.platform
    if system == "darwin":
        return ["/usr/bin/open", "-R", str(path.resolve())]
    if system == "win32":
        return [windows_helper("explorer.exe"), "/select,", str(path.resolve())]
    return None


def process_options() -> dict:
    return {"creationflags": FLAGS} if os.name == "nt" else {"start_new_session": True}


def terminate_tree(proc):
    if os.name == "nt":
        subprocess.run([windows_helper("taskkill.exe"), "/PID", str(proc.pid), "/T", "/F"],
                       capture_output=True, creationflags=FLAGS, timeout=10)
    else:
        # All descendants inherit the new process group. Kill the entire group,
        # including FFmpeg, so cancelled jobs cannot continue writing files.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
