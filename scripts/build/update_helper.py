"""Windows launcher built into each distributable; runs outside the swapped files."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from yt_dw.services.app_update import (APP_EXE, ASSETS, MANAGED, STAGE, TOKEN, RecoveryRequired,
                                       is_link, replace_portable, unpack_portable, version_tuple)
from yt_dw.services.platform import terminate_tree
from yt_dw.services.updater import verify_payload


def wait_for_exit(pid, stage):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        if ctypes.get_last_error() == 87:  # The old process already exited.
            (stage / "helper-ready").touch()
            return
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        (stage / "helper-ready").touch()
        if kernel.WaitForSingleObject(handle, 60_000) != 0:
            raise TimeoutError("ปิดแอปรุ่นเดิมไม่สำเร็จ")
    finally:
        kernel.CloseHandle(handle)


def launch_checked(executable, stage, token, version, env):
    process = subprocess.Popen([str(executable), "--update-health", token], cwd=executable.parent, env=env)
    try:
        deadline = time.monotonic() + 90
        ready = stage / (token + ".ready")
        while process.poll() is None and time.monotonic() < deadline:
            if ready.is_file() and ready.read_bytes() == version.encode("ascii"):
                return
            time.sleep(0.15)
        raise RuntimeError(f"เปิด NZN-YT-DW {version} ไม่สำเร็จ")
    except Exception:
        if process.poll() is None:
            terminate_tree(process)
            process.wait(timeout=15)
        raise


def message(detail):
    ctypes.windll.user32.MessageBoxW(None, detail, "NZN-YT-DW · อัปเดต", 0x10)


def finish(stage, payload):
    shutil.rmtree(stage / "prepared", ignore_errors=True)
    try:
        payload.unlink(missing_ok=True)
    except OSError:
        pass
    (stage / "finished").touch()


def main():
    mode, name, pid, token, version, expected = sys.argv[1:]
    version_tuple(version)
    stage = Path(sys.executable).resolve().parent
    if (stage.name != STAGE or is_link(stage) or mode not in ASSETS or not TOKEN.fullmatch(token)
            or (stage / "handoff").read_text(encoding="ascii") != token
            or Path(name).name != name or ":" in name or not name.lower().endswith(".exe")
            or mode != "single" and name.lower() != APP_EXE.lower()):
        raise ValueError("ข้อมูลสำหรับติดตั้งอัปเดตไม่ถูกต้อง")
    root = stage.parent
    executable = root / name
    payload = stage / ASSETS[mode]
    env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:
        wait_for_exit(int(pid), stage)
    except (OSError, ValueError):
        finish(stage, payload)
        raise
    try:
        if (stage / "handoff").read_text(encoding="ascii") != token:
            raise ValueError("ยกเลิกการส่งต่อให้ตัวช่วยอัปเดต")
        if is_link(executable) or is_link(payload):
            raise ValueError("ตำแหน่งไฟล์อัปเดตไม่ถูกต้อง")
        verify_payload(payload, expected)
        if mode == "installer":
            subprocess.run([str(payload), "/SILENT", "/SUPPRESSMSGBOXES", "/SP-", "/NORESTART",
                            "/RESTARTEXITCODE=3010", "/NOCLOSEAPPLICATIONS", "/DIR=" + str(root)],
                           cwd=stage, env=env, check=True)
            launch_checked(executable, stage, token, version, env)
        else:
            prepared = stage / "prepared"
            prepared.mkdir()
            if mode == "portable":
                unpack_portable(payload, prepared)
                names = (name, *MANAGED[1:])
                if name != APP_EXE:
                    (prepared / APP_EXE).rename(prepared / name)
            else:
                payload.rename(prepared / name)
                names = (name,)
            replace_portable(root, prepared, names, token,
                             lambda: launch_checked(executable, stage, token, version, env))
    except RecoveryRequired:
        raise
    except Exception as exc:
        finish(stage, payload)
        # Restore access to the previous app after a rejected ZIP or successful rollback.
        # For Installer failures, Inno Setup owns recovery and reports its result.
        if mode != "installer" and executable.is_file() and not is_link(executable):
            subprocess.Popen([str(executable)], cwd=root, env=env)
            message(f"อัปเดตไม่สำเร็จ · เปิดรุ่นเดิมแล้ว\n{exc}")
        else:
            message(f"อัปเดตไม่สำเร็จ\n{exc}")
        return
    finish(stage, payload)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        message(str(exc))
