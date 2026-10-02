"""Verify a Mac .app/ZIP/DMG without developer tools on PATH; retain evidence."""
from pathlib import Path
import argparse
import json
import os
import plistlib
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev"))
from macos_dependencies import require_arm64, macho_slices, sha256


def verify(target, signed=False, runs=3):
    if sys.platform != "darwin":
        raise SystemExit("Mac runtime verification requires macOS.")
    work_root = ROOT / "build/macos-verification"
    work_root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="verify-", dir=work_root))
    target = Path(target).resolve()
    if target.suffix == ".zip":
        subprocess.run(["/usr/bin/ditto", "-x", "-k", str(target), str(work)], check=True)
        app = work / "YT-DW.app"
    elif target.suffix == ".dmg":
        mount = work / "mounted"
        mount.mkdir()
        try:
            subprocess.run(["/usr/bin/hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", str(mount), str(target)], check=True)
            if not (mount / "Applications").is_symlink() or os.readlink(mount / "Applications") != "/Applications":
                raise RuntimeError("DMG is missing the drag-to-Applications link")
            subprocess.run(["/usr/bin/ditto", str(mount / "YT-DW.app"), str(work / "YT-DW.app")], check=True)
        finally:
            subprocess.run(["/usr/bin/hdiutil", "detach", str(mount)], check=True)
        app = work / "YT-DW.app"
    else:
        app = target
    with (app / "Contents/Info.plist").open("rb") as stream:
        info = plistlib.load(stream)
    assert info["LSMinimumSystemVersion"] == "13.0" and info["NSHighResolutionCapable"]
    receipt = {"target": str(target), "signed_checks": signed, "runs": [], "bytes": 0, "mach_o_files": 0}
    for file in app.rglob("*"):
        if file.is_file() and not file.is_symlink():
            receipt["bytes"] += file.stat().st_size
            if macho_slices(file):
                require_arm64(file)
                receipt["mach_o_files"] += 1
            if file.name in ("settings.json",) or "Downloads" in file.relative_to(app).parts:
                raise RuntimeError("User data present in package")
    if signed:
        subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)], check=True)
        subprocess.run(["/usr/bin/xcrun", "stapler", "validate", str(app)], check=True)
        subprocess.run(["/usr/sbin/spctl", "--assess", "--type", "execute", str(app)], check=True)
    environment = os.environ.copy()
    environment["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
    for variable in ("PYTHONPATH", "PYTHONHOME", "QT_PLUGIN_PATH", "QML2_IMPORT_PATH"):
        environment.pop(variable, None)
    if environment.get("QTWEBENGINE_DISABLE_SANDBOX") or "--no-sandbox" in environment.get("QTWEBENGINE_CHROMIUM_FLAGS", ""):
        raise RuntimeError("Sandbox must remain enabled")
    for index in range(runs):
        report = work / f"smoke-{index}.json"
        with (work / f"smoke-{index}.log").open("w") as log:
            process = subprocess.Popen([str(app / "Contents/MacOS/YT-DW"), "--smoke-test", str(report)], env=environment,
                                       stdout=subprocess.DEVNULL, stderr=log)
        peak_rss_kib, started = 0, time.monotonic()
        while process.poll() is None:
            rows = subprocess.check_output(["/bin/ps", "-axo", "pid=,ppid=,rss="], text=True)
            entries = [tuple(map(int, line.split())) for line in rows.splitlines() if len(line.split()) == 3]
            descendants = {process.pid}
            while True:
                new = {pid for pid, parent, _ in entries if parent in descendants} - descendants
                if not new:
                    break
                descendants.update(new)
            peak_rss_kib = max(peak_rss_kib, sum(rss for pid, _, rss in entries if pid in descendants))
            if time.monotonic() - started > 90:
                process.kill()
                process.wait()
                raise RuntimeError("Smoke timed out")
            time.sleep(.1)
        if process.returncode:
            raise RuntimeError("Smoke failed; inspect " + str(work))
        result = json.loads(report.read_text())
        assert result["ready"] and result["connected"]
        assert result["tools"] == "เครื่องมือพร้อมใช้งาน"
        assert Path(result["state_directory"]) == Path.home() / "Library/Application Support/YT-DW"
        assert all(check["exit_code"] == 0 for check in result["tool_checks"].values())
        result["peak_process_tree_rss_kib"] = peak_rss_kib
        result["launch_to_exit_seconds"] = time.monotonic() - started
        receipt["runs"].append(result)
    receipt["limits"] = "Smoke readiness and sampled process-tree RAM; Retina, Gatekeeper quarantine, media/player and long-running stability still need manual checks on macOS 13."
    (work / "verification.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    print(work / "verification.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    parser.add_argument("--signed", action="store_true")
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    verify(args.target, args.signed, args.runs)
