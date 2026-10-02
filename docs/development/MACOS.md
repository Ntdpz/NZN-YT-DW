# macOS รุ่นแรก: สถานะและวิธีพัฒนา

เริ่มเตรียมเมื่อ 2 ตุลาคม 2026 จาก working tree branch `main` ที่สะอาด,
HEAD `2c52503`. ใช้ Python + PySide6, core, QueueState, Bridge และ HTML/CSS/JS
ชุดเดียวกับ Windows. เป้าหมาย Apple Silicon / macOS 13 ขึ้นไป; ยังไม่ทำ Intel
หรือ Android และยังไม่มี Mac release ให้ผู้ใช้ดาวน์โหลด.

## สิ่งที่ทำแล้วและหลักฐาน

| งาน | ผลที่ตรวจได้ในรอบนี้ |
| --- | --- |
| OS boundary | `services/platform.py` แยก Finder/Explorer, process tree/group และ data directory; unit tests บน Windows |
| ข้อมูล Mac | `~/Library/Application Support/YT-DW/settings.json` รวม settings, queue, history; temporary work อยู่ใต้ directory เดียวกัน |
| Downloads | ใช้ QStandardPaths.DownloadLocation ของระบบ; เก็บ explicit custom folder และปลายทางของงานเดิม |
| Security S1 | shared command มี `--no-plugin-dirs`; benign plugin probe กับ yt-dlp จริง: positive control โหลดได้, production ไม่โหลด |
| Security S2 | Windows ใช้ transaction SHA256 ที่บังคับ checksum + unique backup + atomic replace; Mac เปิดหน้าดาวน์โหลดทั้งแอป ไม่แก้ไฟล์ใน .app |
| Security S3 | ปฏิเสธ literal private/loopback/link-local/control characters; HTTP(S) download proxy ตรวจ DNS ทุก connection แล้ว connect ด้วย IP ที่ตรวจ; real redirect fixture ไป loopback ถูกบล็อก |
| Player | profile ของ UI/player แยกกัน, off-the-record, deny permissions/download requests, player ไม่มี WebChannel; live YouTube playback ผ่านบน Windows |
| Mac tools | archive yt-dlp 2026.08.19 และ Deno 2.9.5 SHA256 ตรงกับ GitHub release asset; header มี arm64, minimum OS 11 และ 12 ตามลำดับ; **ยังไม่ได้ execute บน Mac** |
| FFmpeg | source FFmpeg 8.1.3, x264, libvpx, Opus, Ogg, Vorbis, LAME ดาวน์โหลดและตรึง SHA256; ตรวจ archive paths; **ยังไม่ได้ compile บน Mac** |
| UI | คง UI ภาษาไทย ฟอนต์ใหญ่ และ wheel HH/MM/SS; เพิ่มเมนู native Mac Copy/Cut/Paste/Select All/Quit/Close, ⌘K และ ⌘Enter; Retina plist/icon เตรียมไว้ แต่ยังไม่ตรวจบน Retina จริง |
| Packaging | spec เดียวมี branch Windows/macOS; Windows prototype build + smoke มีหลักฐานใน build; Mac build/sign/notarize/DMG/ZIP เป็นสคริปต์ที่ยังไม่รัน |

ผลทดสอบและข้อจำกัดปัจจุบันดู [MACOS_PREPARATION_RESULTS.md](MACOS_PREPARATION_RESULTS.md).

## เครื่องและ runner

host ปัจจุบันเป็น Windows. ไม่พบ Mac connection หรือ macOS runner ที่ใช้งานได้
ใน tools/environment. ไม่มี `gh` CLI. GitHub API แบบไม่ล็อกอินอ่าน repository
และ workflows ที่ URL นี้ได้ HTTP 404 จึง **ยืนยันไม่ได้** ว่า repository เป็น private,
Actions เปิดอยู่, มีสิทธิ์/quota หรือมี self-hosted Mac หรือไม่. ไม่อ่าน credential
หรือ private key และไม่ได้ push/dispatch workflow ในรอบนี้.

[GitHub runner images](https://github.com/actions/runner-images) ระบุ `macos-15`
เป็น arm64 และ `macos-15-intel` เป็น x64 ณ วันที่ตรวจ. เพิ่ม `.github/workflows/macos.yml`
สำหรับ manual dispatch/PR บน arm64 พร้อมตรวจ `uname -m`. Workflow บน macOS 15
ไม่แทนการทดสอบ minimum target macOS 13 บนเครื่องจริง.

Manual dispatch มี `run_verification` ค่าเริ่มต้น `false` สำหรับ build อย่างเดียว
ตามคำขอเก็บงานใน Git ก่อน: ข้าม functional tests และการเปิดแอปด้วย
`verify_macos.py`, แต่คงการตรวจ checksum, architecture, minimum OS,
license และ receipt ที่เป็นเงื่อนไขของ build. PR ยังรันทดสอบตามเดิม.
Workflow ไม่อัปโหลด `.app`/DMG/ZIP และไม่สร้าง GitHub Release;
อัปโหลดเฉพาะรายงาน dependency/build/verification ที่มีอยู่.
การ push ซอร์สไม่เริ่ม Mac build เพราะ workflow นี้รับ manual dispatch/PR เท่านั้น.
ยังไม่ได้ dispatch หรือสร้าง Mac binary ใน session นี้ และต้องทดสอบก่อน release.

## สร้างบน Mac สำหรับผู้พัฒนา

ผู้ใช้ปลายทางไม่ต้องทำขั้นตอนเหล่านี้. Build machine ต้องมี Xcode command line
tools, Python 3.12, make, clang และ pkg-config. Build สร้าง FFmpeg จาก source
เพื่อควบคุม minimum OS, codecs, source และ license โดยไม่พึ่ง Homebrew runtime
ของผู้ใช้. ไม่ cross-build .app บน Windows.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/dev/macos_dependencies.py prepare
.venv/bin/python scripts/build/build_macos_tools.py
.venv/bin/python -m unittest discover -s tests/unit -v
.venv/bin/python tests/integration/integration.py
.venv/bin/python tests/integration/advanced_integration.py
.venv/bin/python tests/integration/security_regression.py
.venv/bin/python tests/integration/queue_end_to_end.py
.venv/bin/python tests/ui/time_picker_check.py
.venv/bin/python tests/ui/preview_player_check.py
.venv/bin/python scripts/build/build_macos.py
.venv/bin/python scripts/build/verify_macos.py dist/macos/YT-DW.app
```

`prepare` รันบน Windows ได้เพื่อดาวน์โหลด/ตรวจ SHA256 และ Mach-O เท่านั้น.
สคริปต์ปฏิเสธ binary ที่ไม่มี arm64 หรือ minimum OS สูงกว่า 13. Source lock
อยู่ใน `vendor/macos-dependencies.json`; source hash วัดผ่าน HTTPS ในรอบนี้,
**ยังไม่ได้ตรวจ GPG signature และ security advisories ทุก dependency**.
หาก TLS chain ใช้ไม่ได้ ให้แก้ trust store หรือใช้ mirror HTTPS ทางการที่ตรวจได้
แล้วตรึง hash เดิม ห้ามปิด TLS verification. เปลี่ยน version/source/hash ต้อง review.

FFmpeg build รักษา MP4/MKV/WebM, x264, VP8/VP9, MP3, AAC/M4A, WAV, FLAC,
Opus, Vorbis/OGG, ALAC และ JPG. ตรวจ encoders ที่จำเป็น, version, architecture,
minimum OS และ `otool -L` ว่าไม่มี `/opt/homebrew`, `/usr/local` หรือ build-machine
library ภายนอก. เก็บ build receipt, configure/source tree และ notices ไว้.
ไม่ใช้ `--enable-nonfree`, ไม่ลด codec เพื่อย่อขนาด. Build flags/capabilities
ยังต้องยืนยันบน Mac และเทียบความสามารถ Windows ก่อน release.

## Developer ID และ Notarization

เตรียม Developer ID Application certificate/private key ใน Keychain ของเครื่อง
release หรือ secret store นอก Git. สร้าง notarytool keychain profile จาก Apple
credentials โดยผู้ดูแล; ไม่ใส่ password/token ลง command ที่บันทึกไว้ใน repository.

```sh
.venv/bin/python scripts/build/package_macos.py \
  --identity 'Developer ID Application: YOUR NAME (TEAMID)' \
  --keychain-profile 'YT-DW-notary'
.venv/bin/python scripts/build/verify_macos.py dist/macos-release/YT-DW-3.2.0-macOS-arm64.dmg --signed
.venv/bin/python scripts/build/verify_macos.py dist/macos-release/YT-DW-3.2.0-macOS-arm64.zip --signed
```

สคริปต์ sign Mach-O และ nested bundles จากด้านในออก, เปิด Hardened Runtime,
ใช้ entitlement `allow-jit` สำหรับ Deno/QtWebEngine. ไม่ใช้ `--deep` เพื่อ sign,
ใช้เพื่อ verify. ไม่มี disable-library-validation, `--no-sandbox`, ปิด Gatekeeper,
ลบ quarantine หรือ `spctl --master-disable`. ถ้า JIT/WebEngine ใช้ไม่ได้ให้ตรวจ
crash/signature/log และ entitlement ตามจำเป็น พร้อมหลักฐานบน Mac.

ต้องได้ผล `Accepted` จาก Apple ก่อน staple/validate, ตรวจ `codesign` และ `spctl`.
DMG มี YT-DW.app + symlink ไป Applications + ข้อความวิธีติดตั้ง. ZIP ใช้ ditto
รักษา executable permissions, symlinks และ extended attributes. Notarize/staple
.app ก่อน ZIP, notarize/staple DMG แยก และสร้าง SHA256 หลัง staple.
ยังไม่มี certificate, receipt จาก Apple หรือ signed artifact ในรอบนี้.

## ก่อนแจกจ่ายจริง

- ตรวจ application/tool/library minimum OS ทุก Mach-O; ทดลองบน macOS 13
  และ macOS รุ่นปัจจุบัน, Apple Silicon จริง และ Retina/scaling หลายขนาด.
- ทดสอบ UI, native menu, ⌘K/⌘Enter/⌘C/⌘V/⌘Q/⌘W, file chooser, Finder,
  destination permission, Unicode/ชื่อไฟล์ยาว, path มีช่องว่าง และ filesystem read-only.
- ทดสอบ MP4 แยกภาพ/เสียง, MP3, cuts, ทุก format, languages/tracks,
  thumbnail, playlists/channels, multidownload, clear/reset, inline playback.
- ลอง cancel ขณะ FFmpeg ทำงาน, ปิดแอปกลางหลายงาน, restore คิวหลังเปิดใหม่,
  แทนที่/ย้าย .app และ update ที่ล้มเหลวโดยข้อมูลและ Downloads ยังอยู่.
- ตรวจ launch จาก DMG/read-only, หลังลากเข้า Applications และหลัง unzip;
  ดาวน์โหลดผ่าน browser ให้มี quarantine จริงและทดสอบ Gatekeeper แบบ online/offline.
- ตรวจ signatures/notarization หลังย้ายแอป, ทุก bundled executable/library,
  cold launch หลายรอบ, size, sampled process-tree RAM และ stress 1–4 downloads
  ต่อเนื่องหลายชั่วโมง. `verify_macos.py` เก็บ smoke/size/RAM/เวลาเปิด แต่ไม่ใช่ stress test.
- review advisories และเติม notices/source distribution สำหรับ FFmpeg/codec,
  yt-dlp/Python/OpenSSL, Deno/V8 และ Qt/Chromium. ห้ามเผยแพร่ unsigned prototype
  เป็น release สำหรับผู้ใช้ทั่วไป.
- ปิดข้อจำกัด S3 ก่อนถือว่า network hardening ครบ: proxy ไม่ใช่ OS sandbox,
  FFmpeg/extractor non-HTTP protocols อาจ bypass; WebEngine DNS precheck ไม่ pin
  Chromium connection จึงยังต้องทดสอบ DNS rebinding. ไม่มีโหมด LAN ใน UI รุ่นนี้.

เปรียบเทียบ baseline ก่อน optimize; ไม่ลบ software rendering, native WebEngine,
codec, Security หรือฟีเจอร์เพื่อให้ไฟล์เล็กลง. ไม่เพิ่ม telemetry, โฆษณา,
cookie import หรืออ่านบัญชีอัตโนมัติ.

อ้างอิง: [Qt 6.11 macOS](https://doc.qt.io/qt-6.11/macos.html),
[PyInstaller macOS notes](https://pyinstaller.org/en/v6.22.3/feature-notes.html),
[Apple notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution),
[FFmpeg source](https://ffmpeg.org/download.html),
[FFmpeg license](https://ffmpeg.org/legal.html).
