# ผลตรวจ Android · 2026-10-02

## ข้อสรุปก่อนลงทุน UI เต็ม

**ผลล่าสุดหลังเปลี่ยน FFmpeg:** ใช้ AAR สำเร็จรูป `ffmpegkit-maintained/ffmpeg`
รุ่น full-gpl 7.1.7 ซึ่งรันจริงรายงาน FFmpeg/ffprobe n7.1.5. ตรวจ SHA256 เทียบ
GitHub release asset digest และตรวจ LOAD/RELRO ทั้ง 20 native libs สอง ABI ผ่าน.
Emu API 37 / x86_64 / 16 KB ผ่านรวม MP4 H.264+AAC, แปลง MP3, ffprobe streams,
cancel session และเรียกต่อได้. Python รันจริง 3.12.11; yt-dlp 2026.08.19 และ
QuickJS eval ผ่าน. นี่ไม่ใช่ผล YouTube/EJS challenge หรือมือถือ ARM64.

หลักฐานใหม่: [ffmpegkit-candidate.json](../ffmpegkit-candidate.json) และ
[ผลทดสอบ](RESULTS.md). AAR pinned SHA256:
`07ebecf09e6adf1bec3b6ba589220b641919617a14be171be0e628f4b7aef88c`.
Source tag ชี้ commit `093636898e2c8db3afc04d5cbec6e4d5fd629269`.
[Release ที่ตรวจ](https://github.com/ffmpegkit-maintained/ffmpeg/releases/tag/v7.1.7-lts-android).
เป็น community fork; hash ไม่ใช่การรับรองผู้เผยแพร่. ไม่ได้ build FFmpeg เอง.

AAR มี GPLv3 และ third-party notices แต่ `source.txt` ยังชี้โครงการ arthenica เดิม.
จึงยังไม่รับรอง corresponding source ครบกับ patched binary และยังบล็อก release.
ยังต้องตรวจนโยบายใบอนุญาตของแอป/ซอร์สทั้งหมดก่อนแจกแบบ full-gpl.
JNI adapter ใช้ argument arrays และ cancel เฉพาะ session ID; ไม่ใช้ shell.
FFmpegKit ไม่มี CLI executable ให้ yt-dlp เรียก postprocessor เดิมตรง ๆ:
ขั้น downloader ต้องแยก extract/download ที่ผ่าน network policy ออกจากการรวม/แปลง
ด้วย JNI และทดสอบ format selection/fragmented streams จริงก่อนถือว่า engine พร้อม.
QuickJS eval อย่างเดียวไม่พิสูจน์ EJS challenge. หลังจากการประเมินชุดแรก
ได้เพิ่ม INTERNET สำหรับ diagnostic: Emu x86_64 ดึง metadata คลิปสาธารณะ
ผ่าน authenticated CONNECT proxy, รวม MP4 ภาพ+เสียง, แปลง MP3 และ commit
MediaStore ผ่านแล้ว. ผลนี้ไม่ยืนยัน challenge EJS ทุกชนิดหรือมือถือ ARM64.
ต่อ DownloadJobEngine/คิว/foreground notification และปุ่มตัวอย่างแล้ว.
ตรวจ GitHub releases/latest ซ้ำ 2 ต.ค. 2026 ยังชี้
[yt-dlp 2026.08.19](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.08.19)
ตรงกับรุ่นใน APK. ดู [ผลทดสอบล่าสุด](RESULTS.md); ข้อความด้านล่างเป็นหลักฐานชุดเดิม.

รายละเอียดชุดเดิมด้านล่างเก็บเป็นหลักฐานการปฏิเสธ ไม่ใช่สถานะ FFmpegKit ใหม่.

ยังไม่ผ่านเกณฑ์ใช้ `youtubedl-android 0.18.1` เป็น download engine โดยตรง.
ต้นแบบนี้เป็น **offline native probe** และแกนคิว JVM ไม่ใช่ APK ดาวน์โหลด YouTube.
ไม่เปิด INTERNET ใน manifest และบล็อก release build. ไม่ได้เริ่มงาน Mac.

อ่าน AGENTS.md, SECURITY.md, SECURITY_REVIEW.md และโค้ดจริงจาก HEAD `c28b653`
ก่อนแก้; Git status เริ่มต้นสะอาด. ยืนยัน S1 จาก `--no-plugin-dirs`, S2 จาก
updater ที่บังคับ SHA256, และ S3 จาก proxy/interceptor กับข้อจำกัด non-HTTP และ
Chromium rebinding ที่ยังอยู่. Windows unit tests ปัจจุบันผ่าน 34 กรณี;
ไม่ได้รันทดสอบ security integration ใหม่กับเครื่องมือ Android หรือรับรองว่า S3 ปิดแล้ว.

## เครื่องมือที่ตรวจจริง

หลักฐานรายไฟล์และ SHA256: [toolchain-candidate.json](../toolchain-candidate.json).
ตรวจ checkout tag `0.18.1` ซึ่งชี้ commit `d725d5c9a18c3a99a13ee0308bf78275dc310760`.
Maven Central metadata ระบุล่าสุดเป็น `0.18.1` เช่นกัน; binary ที่ใช้ probe
มาจากไฟล์ใน commit นี้ **ไม่ใช่ AAR Maven ที่ตรวจเทียบแล้ว**.
ไม่ได้ตรวจ publisher GPG signature; hash ป้องกันไฟล์เปลี่ยนหลัง review ไม่ใช่การรับรอง upstream.

| ส่วน | สิ่งที่พบจริง | สถานะ |
|---|---|---|
| Wrapper | GPL-3.0; README บอก Python 3.8 แต่ archive จริงมี `python3.12` | ไม่ใช้ Java/Kotlin wrapper ใน APK |
| Python | ARM64 / x86_64 launchers และ archive; Python 3.12 จาก path, patch ยังต้องเรียกบน Android | ยังไม่ยืนยันโหลด native interpreter สำเร็จ |
| yt-dlp เดิม | version.py ใน zip ระบุ `2025.11.12` | เก่ากว่ารุ่นปัจจุบันที่ตรวจ |
| yt-dlp สำหรับ probe | official zipimport `2026.08.19`, มี `yt_dlp_ejs` bundled | ดาวน์โหลดและเทียบ SHA256 แล้ว; ต้องตรวจ EJS challenge จริง |
| QuickJS | string ใน ARM64 ระบุ `2025-04-26`; binary ELF alignment ผ่าน | MIT upstream; ยังไม่ยืนยัน YouTube challenge บนมือถือ |
| FFmpeg / ffprobe | ARM64 executables มี GPL/version3 flags, libavformat 61 / libavutil 59; patch version ยังไม่ยืนยัน | GPLv3-or-later ตาม flags; complete transitive notices/source ยังขาด |
| 16 KB | ตรวจทั้งหมด 514 ELF payloads สอง ABI รวมใน ZIP; มี 10 ที่ไม่ผ่าน | **บล็อก consumer release** |
| API / ABI | upstream minSdk 24, probe minSdk 29, ARM64 default | เป็นเป้าหมาย Android 10+ ไม่ใช่ผลรับรองบนอุปกรณ์ |

5 ไฟล์ที่ไม่ผ่านต่อ ABI อยู่ใน `libffmpeg.zip.so`:
`usr/lib/libsharpyuv.so`, `libwebpdecoder.so`, `libwebp.so`, `libwebpdemux.so`,
`libwebpmux.so`. PT_LOAD p_align=4096. ไม่ได้ตัด WebP/codec ออกเพื่อให้ผ่าน.
ตรวจ top-level native libs ของ APK ที่สร้างแล้วด้วย: รวม `libandroidx.graphics.path.so`
ผ่าน static ELF check; ผลนี้ไม่ได้ลบความล้มเหลวของ dependency ภายใน archive.

SHA256 ของ official yt-dlp ที่ใช้:
`1fa6733c37ea6fb51c99ad8fe785e7b7e5f3246c9b980230329d4fb72ed8d4d6`.
เป็นค่า asset digest ของ GitHub release ที่เทียบกับไฟล์ที่ดาวน์โหลดจริง.
zipimport มีโค้ด Unlicense/ISC/MIT ตาม upstream; ต้องรวม third-party notices ให้ครบก่อนแจก.
ไม่มี runtime updater, pip install, remote EJS component download หรือ plugin ในแอป.

### จุดขัดข้อกำหนดใน wrapper

`library/src/main/java/com/yausername/youtubedl_android/YoutubeDL.kt:130–139`
ใช้ `/system/bin/sh -c` กับ `pstree -p $id | grep ... | xargs kill`.
`id` เป็น caller processId ไม่ใช่ OS PID โดยอัตโนมัติ. จึงยังรับประกันหยุดลูก
FFmpeg ไม่ได้จาก source review. ไม่ได้ exploit หรือทดสอบยกเลิก wrapper บนมือถือจริง.
APK นี้ไม่เรียก wrapper, updater หรือ cancellation helper นั้น.
OfflineProbe หยุด direct process เท่านั้น; ยังไม่ใช่ process-group cancellation
สำหรับงาน download ที่มี subprocess. ต้องทำ supervisor และ integration tests ก่อนเปิดงานจริง.

## ทางเลือกที่เสนอ

1. **สร้าง native bundle ใหม่จาก pinned source** ของ Python + QuickJS + FFmpeg
   และ dependency ทุกตัวด้วย NDK ที่รองรับ 16 KB; เก็บ recipe/toolchain hashes,
   configure flags, SBOM, license texts และ corresponding source. คง codec เดิม
   แล้วตรวจ ELF ทุกชั้น/ZIP alignment/runtime บน 4 KB และ 16 KB. ใช้ตัวเรียก
   process ของ YT-DW แบบ argument list + supervisor แทน wrapper. เป็นทางเลือกหลัก
   เพราะแก้ปัญหา layout และ provenance โดยไม่ลด security/codec.
2. **ทำ fork ของ wrapper พร้อม native bundle ใหม่** แก้ shell cancellation,
   ปิด updater APIs, ตรึง current yt-dlp/EJS, ตรวจ extraction/symlink และ bounded logs.
   ภาระ GPL และ native/transitive source ยังคงอยู่; fork อย่างเดียวไม่แก้ ELF 4 KB.
3. **ประเมิน Python embedding เช่น Chaquopy** เป็น spike แยกหากการสร้าง bundle
   ล้มเหลว. ต้องตรวจ Python/API/ARM64/16 KB ของรุ่นที่จะเลือก รวม subprocess EJS
   และ FFmpeg ก่อนเลือก; ยังไม่ได้ตรวจ dependency ทางเลือกนี้และไม่อ้างว่าผ่าน.

ยังไม่ได้ build FFmpeg จาก source หรือประกาศว่าตัวเลือกใดผ่านมือถือจริง.
ไม่ใช้เว็บแปลงไฟล์หรือขอให้ผู้ใช้ติดตั้ง Termux/Python/FFmpeg.

## หลักฐาน upstream

- [Wrapper release / QuickJS และประกาศ 16 KB](https://github.com/yausername/youtubedl-android/releases/tag/0.18.1)
- [Source ที่ตรวจ](https://github.com/yausername/youtubedl-android/tree/d725d5c9a18c3a99a13ee0308bf78275dc310760)
- [yt-dlp 2026.08.19](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.08.19)
- [YouTube EJS / supported runtimes](https://github.com/yt-dlp/yt-dlp/wiki/EJS)
- [Android: ต้องตรวจ ELF และ dependencies ทั้งหมดสำหรับ 16 KB](https://developer.android.com/guide/practices/page-sizes)

## งานที่ต้องผ่านก่อน APK ดาวน์โหลด

- Native versions, FFmpeg encoders/protocols, TLS CA set, complete licenses/source,
  dependency advisories และ current yt-dlp/EJS challenge บนมือถือ ARM64 จริง.
- Network policy ต้องตรวจ initial URL, DNS ทุก address, checked-IP connection,
  redirect/CDN/thumbnail/IPv4-mapped IPv6/6to4/NAT64 และ DNS rebinding.
  FFmpeg ต้องรับ media ใน app storage และจำกัด protocols; ยืนยันไม่ bypass ผ่าน
  external downloaders หรือ extractor networking อื่น. Proxy/hostname allowlist
  อย่างเดียวไม่ใช่ OS sandbox. ไม่อ้าง SSRF protection ก่อน integration tests.
- ไม่มี remote WebView ใน probe. ระยะ preview ต้อง isolate profile/permissions,
  ปิด bridge/file access/popups และทดสอบ redirect/rebinding จริงก่อนเปิด.
- Persist queue transactionally; MediaStore pending record + SAF URI permission,
  storage full/cancel/error rollback เฉพาะไฟล์ของงาน, ไม่เขียนทับไฟล์ผู้ใช้.
- Scheduler/notification cancel/child process shutdown, network loss, lock screen,
  force-stop, kill/reopen, FGS timeout บน Android หลายรุ่น และ RAM 2–4 GB.
- Cold/warm startup distributions, peak RAM/CPU/thermal/energy และ APK release size
  บน ARM64. ผล emulator debug เป็น baseline เท่านั้น ห้ามใช้เป็นเป้าหมายสินค้า.
