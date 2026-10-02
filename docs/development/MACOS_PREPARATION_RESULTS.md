# ผลตรวจ macOS preparation · 2 ตุลาคม 2026

นี่เป็นผลจาก **Windows** และการอ่านไฟล์ Mach-O บน Windows.
ยังไม่มี Mac build, runtime test, DMG, Developer ID signature หรือ notarization
ที่ทำสำเร็จในรอบนี้. ไม่ถือว่า Mac prototype พร้อมแจกจ่าย.

เริ่มจาก branch `main`, HEAD `2c52503`, Git status สะอาด. อ่าน AGENTS.md,
SECURITY.md และ SECURITY_REVIEW.md และตรวจโค้ดก่อนแก้. ทำงานใน repository
เดิม, ไม่มีโค้ด UI/core แยกชุด และไม่ได้ push/dispatch workflow.

## ตรวจแล้ว

| คำสั่ง / ขอบเขต | ผล |
| --- | --- |
| `python -m unittest discover -s tests/unit -v` | **34 tests ผ่าน**: core, paths, format arguments, cancel, frozen tools, network, update transaction, archive traversal, arm64/minimum OS |
| `tests/integration/security_regression.py` | real yt-dlp: benign plugin positive control import, production ปิด import; public fixture redirect ไป loopback ถูกปฏิเสธก่อนถึง private handler |
| `tests/integration/integration.py` | real yt-dlp/FFmpeg: metadata, MP4, MP3, Unicode path, progress, ffprobe และ no-overwrite |
| `tests/integration/advanced_integration.py` | MKV/WebM/M4A/AAC/WAV/FLAC/Opus/Vorbis/ALAC, exact cut, JPG/thumbnail และภาษาเสียง/track จริง |
| `tests/integration/queue_end_to_end.py` | สองงานพร้อมกัน, pause, reorder, cancel/retry, history, collection, selected/all enqueue, persist/restore, stop/clear และ graceful close |
| `tests/ui/time_picker_check.py` | wheel HH/MM/SS ผ่าน scroll/click/keyboard, bounds, EOF, cancel/apply และ reset ไม่เปลี่ยน mode/folder/queue |
| `tests/ui/visual_check.py` | ฟอนต์ไทย/contrast/focus, หลาย viewport, dialogs, formats, batch/queue/metadata/error; Windows offscreen software rendering |
| `tests/ui/preview_player_check.py` | live YouTube เล่นในหน้าเดิม, sound enabled, seek/pause/expand/close/reopen, restricted message, player ไม่มี WebChannel |
| `scripts/dev/macos_dependencies.py prepare` | archive hashes ตรง lock; yt-dlp/Deno ตรง GitHub publisher SHA256; yt-dlp มี arm64 min OS 11, Deno arm64 min OS 12; **ไม่ได้ execute Mac binaries** |
| shared PyInstaller spec Windows | สร้าง portable prototype แล้วเปิด UI และตรวจ version ของเครื่องมือ bundled ได้ |
| `scripts/build/verify_release.py … --portable-only` | โฟลเดอร์แยกและ PATH เฉพาะเครื่องมือ Windows: เปิดโปรแกรม, tool versions, FFmpeg แปลง MP3 และตัดช่วง local fixture 1–3 วินาทีผ่าน |
| `compileall`, `git diff --check` | ผ่าน; Git แจ้ง LF normalization ตาม repository ไม่มี whitespace error |
| Archify update/check | source/spec/HTML manifest ตรงกัน; hook ใช้ `.venv/Scripts` บน Windows และ `.venv/bin` บน Mac, core.hooksPath เป็น `.githooks` |

Security tests ใช้ temporary media/benign marker และ injected fixture policy
เฉพาะ test process. ไม่มี production CLI/env switch เปิด LAN.
การอัปเดตที่ checksum หาย/ผิด, cancel และ interrupted atomic replace ตรวจด้วย
temporary bytes/mock failure; **ไม่ได้ติดตั้ง upstream update จริง**.
Windows ZIP/single EXE/installer/uninstall **ยังไม่ได้ build/reverify ทั้งชุด** ในรอบนี้.

Qt offscreen checks มี GPU context/mailbox diagnostic แต่ทุก functional assertion
ด้านบนผ่านด้วย software rendering; ไม่ปิด Chromium sandbox/TLS.
Windows build ครั้งแรกใช้ PATH ทั่วไปแล้วพบ QtCore DLL คนละชุด. ตรวจ PE imports
และสร้างใหม่ด้วย PATH ที่จำกัดตาม Build.ps1 เดิมแล้วผ่าน. สคริปต์ Windows เดิม
จึงยังต้องรักษาการแยก build environment นี้.

## การวัดที่มีหลักฐาน

- Windows portable prototype ประมาณ **777,087,321 bytes** ก่อนบีบอัด
  (รวม bundled tools). ไม่ใช่ขนาด Mac และไม่ใช่ release-size gate.
- Windows prototype smoke UI ready ประมาณ **0.78 วินาที**;
  isolated portable launch + tool checks + local conversion + exit ประมาณ
  **4.61–4.7 วินาที**. ตัวหลังไม่ใช่เวลา UI เปิดอย่างเดียว.
- Mac app/DMG/ZIP size, cold/warm startup, process-tree RAM และความเสถียร:
  **ยังไม่ได้วัด**. `verify_macos.py` เตรียมวัด size, readiness และ sampled
  peak process-tree RSS หลายรอบ; ยังต้อง stress test หลายชั่วโมงก่อน optimize.

## Archify delivery

เปิด HTML ทั้งสองใน Codex และอ่านภาพ light/dark จาก artifacts ที่ส่งมอบ.
Automated browser ตรวจ 1440×900, 1600×1000, 1920×1080, 2048×1320:
containment ผ่าน; screenshots light/dark ที่ 1440×900 และ 2048×1320.
ไม่มี labels ทับ nodes/เส้นที่กำกวมจากภาพที่ตรวจ. ภาษาเนื้อหาเป็นไทย;
Viewer UI และ html lang ใช้ English fallback.

| Diagram | HTML | Deterministic validation | Browser evidence | Visual review | Correction rounds |
| --- | --- | --- | --- | --- | --- |
| architecture | [system.html](../architecture/system.html) | 9/9 showcase, 0 errors/warnings | passed | passed | 1: HTTP(S) label เลื่อนตาม diagnostic |
| workflow | [download.html](../architecture/download.html) | 9/9 showcase, 0 errors/warnings | passed | passed | 0 |

Specification SHA256 / artifact SHA256:

```text
architecture specification: 56ce74afabc5b22155f3a9051697eb3e71e459a2e0bd3461e114b7172003df6c
architecture artifact: f9b00473720fd0926998e729041116d624a9a15c41e59d59eda234a5183cfead
workflow specification: 68066fdd7c8a09e851b898fbdecca63ef35d00e5073a93d530cc3c63d447255c
workflow artifact: 1bb9d6747319982d05ecbf4854dd0ea5537c07638f60f6eb948e35f2e23ffd70
```

Receipts เป็น `*.html.deliver.json` และ `*.visual-check.json` ใน docs/architecture.
Browser receipt รายงาน visualReview=pending ตามแบบของ Archify; ตารางข้างบน
เป็นผล inspection โดย image-capable reviewer แยกจาก automated receipt.
ไม่เขียนทับ browser evidence ให้เป็นผล visual review.

## ยังต้องทำบน Mac / ก่อน release

ยังยืนยัน runner ของ repository ไม่ได้ (unauthenticated API HTTP 404 และไม่มี
Mac connection ใน session). Workflow arm64 เตรียมไว้แต่ยังไม่รัน. ต้อง compile
FFmpeg, รัน unit/Qt/integration, สร้าง .app, ตรวจ nested libraries/Mach-O/minimum OS,
playback/JIT/Retina/native shortcuts/Finder/Downloads/Application Support,
macOS 13 จริง, Developer ID/Hardened Runtime/notarization/stapling,
DMG/ZIP/Gatekeeper quarantine และการอัปเดตโดยคิว/ไฟล์ยังอยู่.

**S3 ยังแก้ไม่ครบ**: ตรวจ HTTP(S) ทุก proxy connection แล้ว แต่ proxy ไม่ใช่
OS network sandbox. ยังต้องออกแบบ/ทดสอบ non-HTTP tool protocols, FFmpeg
manifest behavior และ Chromium DNS rebinding. Source signatures, security
advisories และ license/source redistribution ของทุก dependency ยังต้อง review.
ดู [MACOS.md](MACOS.md) สำหรับขั้นตอนและ release checklist.

หลักฐานเพิ่มในเครื่อง (generated/ignored): `build/test-results/`,
`build/macos-cache/verification.json`, `build/release-verify-*/result.json`.
ไม่มีการลบ Downloads, settings, คิว, backup หรือแพ็กเกจผู้ใช้เดิมระหว่างงาน.

## รอบเก็บงานใน Git ตามคำขอผู้ใช้

เพิ่ม manual workflow แบบ build อย่างเดียว (`run_verification=false`) เพื่อเก็บ
ซอร์สและขั้นตอน build ก่อนเผยแพร่. รอบนี้ไม่ได้รัน unit/integration/UI tests
ซ้ำ, ไม่ dispatch Mac workflow และไม่สร้าง Release หรืออัปโหลดตัวแอป.
ตรวจความสอดคล้องของเอกสารด้วย architecture hook ก่อน commit ตาม AGENTS.md.
Host ยังเป็น Windows จึงยังไม่มี `.app`/DMG หรือผล build Mac ใหม่;
ผลทดสอบในตารางข้างบนเป็นหลักฐานจากรอบพัฒนาก่อนหน้านี้.
