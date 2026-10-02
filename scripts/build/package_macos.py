"""Developer ID signing, notarization, DMG + ZIP. Never changes Gatekeeper."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev"))
from macos_dependencies import macho_slices, require_arm64, sha256
APP = ROOT / "dist/macos/YT-DW.app"


def run(args):
    return subprocess.run([str(a) for a in args], check=True, capture_output=True, text=True).stdout


def sign(identity):
    if not identity.startswith("Developer ID Application:"):
        raise ValueError("Use a Developer ID Application identity from an external keychain")
    entitlements = ROOT / "scripts/build/macos-entitlements.plist"
    candidates = sorted((p for p in APP.rglob("*") if p.is_file() and not p.is_symlink()), key=lambda p: len(p.parts), reverse=True)
    for file in candidates:
        if macho_slices(file):
            require_arm64(file)
            args = ["/usr/bin/codesign", "--force", "--timestamp", "--options", "runtime", "--sign", identity]
            # Executables that host V8/Qt JIT need allow-jit. No blanket library-validation or sandbox bypass.
            if file.name in ("deno", "QtWebEngineProcess", "YT-DW"):
                args += ["--entitlements", str(entitlements)]
            run(args + [file])
    # Sign nested bundle containers after their code, then the outer application.
    bundles = sorted((p for p in APP.rglob("*") if p.is_dir() and not p.is_symlink() and p.suffix in (".framework", ".app")), key=lambda p: len(p.parts), reverse=True)
    for bundle in bundles + [APP]:
        run(["/usr/bin/codesign", "--force", "--timestamp", "--options", "runtime", "--entitlements", entitlements, "--sign", identity, bundle])
    run(["/usr/bin/codesign", "--verify", "--deep", "--strict", "--verbose=2", APP])


def notarize(path, profile, output):
    text = run(["/usr/bin/xcrun", "notarytool", "submit", path, "--keychain-profile", profile, "--wait", "--output-format", "json"])
    receipt = json.loads(text)
    output.write_text(json.dumps(receipt, indent=2) + "\n")
    if receipt.get("status") != "Accepted":
        raise RuntimeError("Apple notarization was not accepted; inspect the stored receipt")
    return receipt


def package(identity, profile):
    if sys.platform != "darwin":
        raise SystemExit("Signing/notarization/DMG creation require macOS.")
    with (APP / "Contents/Info.plist").open("rb") as stream:
        version = plistlib.load(stream)["CFBundleShortVersionString"]
    output = ROOT / "dist/macos-release"
    output.mkdir(parents=True, exist_ok=True)
    # Each run gets new staging; no deletion of app/user data/backups.
    stage = Path(tempfile.mkdtemp(prefix="ytdw-release-", dir=ROOT / "build"))
    sign(identity)
    notarize_zip = stage / "notarize.zip"
    run(["/usr/bin/ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", APP, notarize_zip])
    notarize(notarize_zip, profile, output / "app-notarization.json")
    run(["/usr/bin/xcrun", "stapler", "staple", APP])
    run(["/usr/bin/xcrun", "stapler", "validate", APP])
    run(["/usr/sbin/spctl", "--assess", "--type", "execute", "--verbose=2", APP])
    payload = stage / "DMG"
    payload.mkdir()
    run(["/usr/bin/ditto", APP, payload / APP.name])
    (payload / "Applications").symlink_to("/Applications", target_is_directory=True)
    (payload / "วิธีติดตั้ง.txt").write_text("ลาก YT-DW ไปที่ Applications แล้วเปิดจาก Applications\nไฟล์ดาวน์โหลดอยู่ใน Downloads · คิวเก็บแยกจากแอป\n", encoding="utf-8")
    dmg = output / f"YT-DW-{version}-macOS-arm64.dmg"
    archive = output / f"YT-DW-{version}-macOS-arm64.zip"
    if dmg.exists() or archive.exists():
        raise RuntimeError("Release files already exist; preserve them and choose a new version/output directory")
    run(["/usr/bin/hdiutil", "create", "-volname", "YT-DW", "-srcfolder", payload, "-format", "UDZO", dmg])
    run(["/usr/bin/codesign", "--timestamp", "--sign", identity, dmg])
    notarize(dmg, profile, output / "dmg-notarization.json")
    run(["/usr/bin/xcrun", "stapler", "staple", dmg])
    run(["/usr/bin/xcrun", "stapler", "validate", dmg])
    run(["/usr/bin/ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", APP, archive])
    (output / "SHA256SUMS.txt").write_text("".join(f"{sha256(file)}  {file.name}\n" for file in (dmg, archive)))
    print("Signed/notarized DMG and ZIP created. Run verify_macos.py before release.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--identity", default=os.environ.get("YT_DW_SIGNING_IDENTITY"))
    parser.add_argument("--keychain-profile", default=os.environ.get("YT_DW_NOTARY_PROFILE"))
    args = parser.parse_args()
    if not args.identity or not args.keychain_profile:
        parser.error("Provide an external Developer ID identity and notarytool keychain profile; never commit credentials.")
    package(args.identity, args.keychain_profile)
