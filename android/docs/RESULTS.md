# ผลทดสอบต้นแบบ · 2026-10-02

## คิวดาวน์โหลดและ notification ล่าสุด

- Full instrumented suite ล่าสุด 8/8 ผ่านหลังแก้ service lifecycle: คง busy จน
  onDestroy และ stopForeground/stopSelf บน Main. รอบก่อนหน้า 7/8 พบ
  notification หายเมื่อ service ปิดชนรอบใหม่; ไม่ใช้ผลรอบที่ fail ยืนยันผ่าน.
- Host regression Windows 34/34, native audit 3/3, architecture update/check ผ่าน.
- APK debug ล่าสุด ARM64 60,788,576 bytes / x86_64 62,732,603 bytes;
  actual APK native/assets/hash/permissions/debug-v2-signature audit ผ่านทั้งคู่.
  SHA256 อยู่ใน evidence.json และ ignored build/android-audit/artifacts/*.verify.json.
- Cold launch ตัวอย่างเดียว 3,584 ms; idle PSS 66,129 KiB / RSS 187,768 KiB.
  ไม่ใช่ peak RAM หรือ baseline มือถือจริง. ยังไม่วัดแบตเตอรี่/ความร้อน.
- เปิดรุ่นใหม่ใน Emu และตรวจ screenshot fontScale 2.0 แล้ว. คำสั่งเพิ่มเติม
  ที่จำลองแชร์/แตะหน้าจอผ่าน ADB ถูกระบบตรวจอนุมัติอัตโนมัติปฏิเสธ
  โดยไม่ระบุเหตุผลเพิ่มเติม; ไม่เพิ่มผล manual UI/network-loss จากคำสั่งนี้.
- Emu API 37 / x86_64 / page size 16,384 / RAM configured 2 GB เท่านั้น.
- `QueueServiceInstrumentedTest` 2/2 ผ่าน: คิว MP4 360p และ MP3 128 kbps
  จากคลิปสาธารณะ jNQXAC9IVRw สำเร็จขณะดับหน้าจอ, MediaStore pending=0,
  ไม่มี active slot ซ้อน; notification cancel ทำให้งาน CANCELLED และลองใหม่เป็น
  QUEUED ได้. เป็นช่วงทดสอบสั้น ไม่ใช่ Doze/OEM/low-memory หรือ 6-hour budget.
- `ProcessCancellationInstrumentedTest` 1/1 ผ่าน: Python สร้าง child sleep
  ใน session ของงาน, cancel หยุด parent และ child (ไม่เหลือ live child) แล้ว
  OfflineProbe เรียกต่อได้. ยังไม่ใช่การพิสูจน์ subprocess ทุกเส้นทางของ yt-dlp.
- Kotlin core 20/20 ผ่าน รวม transaction copy ที่คง RUNNING/CANCELLING,
  1 slot และ cancel หลัง storage commit ต้องเก็บ SUCCESS พร้อม URI.
- ก่อนรอบ service: appSampleActionCreatesCommittedOutputs 1/1 ผ่าน และ
  กดปุ่มตัวอย่างจริงบน UI ได้ MP4 744,412 bytes / MP3 163,336 bytes
  ชื่อ yt-dw-sample-62f83985.* pending=0. กดยกเลิกรอบถัดไปแสดงยกเลิกดาวน์โหลด
  และไม่มี MediaStore sample pair ใหม่; ไม่ได้ยืนยัน cancel ทุก phase.
- ใช้ app-owned temp, pinned TLS/checked IP, argument arrays, ปิด plugins/config/
  updater. Manifest เพิ่มเฉพาะ INTERNET + FGS + FGS_DATA_SYNC + notification
  และ AndroidX internal signature permission; ไม่มี storage/all-files/account.
- ขั้นก่อน consumer release: physical ARM64/Android 10+ หลายรุ่น, network-loss,
  storage-full/provider failures, SAF, current target/onTimeout, licenses/source,
  protocol bypass/malformed media, battery/heat/peak RAM และ signed update.
  compile/target ยัง 34 สำหรับ debug; limit 20 นาทีเป็น cooperative prototype.

## หลักฐานก่อนเชื่อมคิวกับ downloader (ประวัติ)

- Emu API 37/x86_64/16 KB: ACTION_SEND text/plain เติมลิงก์ YouTube ลงช่องกรอก
  โดยไม่เริ่มงานเอง; เพิ่ม MP4 ลงคิวได้และอ่าน AtomicFile กลับมาหลัง force-stop.
- ยกเลิกงานที่รอและลองใหม่ได้; ทั้งสองสถานะเขียนลงไฟล์คิวจริง.
- แชร์ `https://localhost/...` ถูกปฏิเสธและคิวเดิมยังอยู่. Kotlin core tests 10/10;
  UI รองรับ font scale 2.0 แบบเลื่อนหน้าจอได้.
- APK รุ่นล่าสุดมี INTERNET สำหรับ network diagnostics; หน้าคิวยังไม่เริ่ม `RUNNING`.
  Notification, storage-full, network-loss และมือถือ ARM64 จริงยังไม่ได้ทดสอบ.
- `DownloadsWriter` บันทึก MP4/MP3 จำลองผ่าน MediaStore บน Emu ได้ 2 ไฟล์
  ใน `Download/YT-DW/`: 21,338 และ 11,202 bytes, `is_pending=0`; ไม่มีสิทธิ์
  storage/all-files. ขั้นยกเลิกหลังสร้าง pending URI ทดสอบ rollback เฉพาะ URI ใหม่นี้แล้ว.
  ยังไม่ใช่การบันทึกสื่อจาก YouTube หรือผลทดสอบพื้นที่เต็ม.
- `PublicDestination` และ `PinnedHttpsDownloader` ตรวจ public DNS ทุกคำตอบ,
  ต่อ numeric IP พร้อม SNI/TLS hostname check, ตรวจ redirect ใหม่ และลบเฉพาะ
  part file ที่สร้าง. Core JVM 18/18 ผ่าน รวม private/mixed DNS, redirect,
  oversize, incomplete, cancel. Instrumented test 1/1 บน Emu ดึง
  `https://www.google.com/robots.txt` ผ่าน TLS จริงและปฏิเสธ loopback.
  ยังไม่ผูก yt-dlp/YouTube, และยังไม่อ้างว่า egress/SSRF ป้องกันครบ.
- `MediaPlanner` ผ่าน 3/3 cases ในจำนวน 18 core tests: เลือก direct HTTPS
  MP4 H.264/AAC ตามเพดานคุณภาพ, fallback combined และเสียง MP3; ปฏิเสธ
  manifest/fragments ในต้นแบบ. ใช้กับ metadata จากคลิปทดสอบจริงแล้ว.
- `LoopbackConnectProxy` รับเฉพาะ CONNECT HTTPS:443 พร้อม token, ตรวจทุก DNS
  answer แล้วต่อ checked numeric IP; Emu test ยืนยัน 407 เมื่อไม่มี token,
  403 สำหรับ loopback/mixed DNS, และ TLS ไปเว็บสาธารณะผ่าน tunnel.
- `YtDlpMetadataProbe` ใช้ Python/yt-dlp/QuickJS ที่ตรึงไว้, ปิด config/plugin,
  ไม่ remote-update เครื่องมือ; Python `sitecustomize` ปฏิเสธ direct socket
  และ self-test ก่อนรัน. บน Emu ดึง metadata คลิปสาธารณะ
  `jNQXAC9IVRw` ผ่าน broker ได้ พร้อมสตรีมภาพและเสียงแยกกัน. ไม่ถือว่า
  เป็น OS sandbox หรือพิสูจน์ challenge EJS ทุกแบบ.
- Instrumented media test บน Emu ผ่าน: ดึงสตรีม HTTPS จริง, FFmpegKit รวม
  MP4 ภาพ+เสียงและแปลง MP3 ใน app cache, ffprobe เห็น video+audio และ MP3,
  MediaStore commit `Download/YT-DW/yt-dw-real-test-29eb6f9c.mp4`
  744,412 bytes กับ `.mp3` 163,336 bytes, `is_pending=0`. ไฟล์ทดสอบ
  คงอยู่ใน Downloads ของ Emu; ไม่ลบไฟล์ผู้ใช้.
- หลังเพิ่ม guard/hash และ negative case: full instrumented suite 4/4 ผ่าน;
  รอบสุดท้ายบันทึก MP4/MP3 อีกคู่ชื่อ `yt-dw-real-test-f22cf739.*`
  ขนาดเท่ากันและ `is_pending=0`. Windows unit 34/34, native audit 3/3.
- APK debug ARM64 60,706,470 bytes และ x86_64 62,672,489 bytes ผ่าน
  actual APK hash/native/permission/signature audit; ARM64 ยังไม่ได้รันบนเครื่องจริง.
- ข้อจำกัด: งานนี้เป็น instrumented diagnostic ไม่ได้เชื่อมเข้าคิว/ปุ่มใน UI;
  ยังไม่ทดสอบ cancel ระหว่าง network จริง, ดับจอระหว่างดาวน์โหลดจริง,
  network-loss, storage-full, ARM64 physical, battery/heat หรือ background
  scheduler. ยังไม่ยืนยัน egress protection ครบทุก protocol/ทางเลี่ยง.
- หลักฐาน XML และ JSON อยู่ใน ignored `build/android-audit/ffmpegkit-7.1.7/`;
  ภาพหน้าคิวใน `android/docs/assets/queue-*.png`.

## ผลก่อนเพิ่มหน้าคิว: FFmpeg สำเร็จรูปใหม่

- FFmpegKit maintained full-gpl 7.1.7 AAR: SHA256 ตรง release asset digest;
  ELF LOAD/RELRO 20 ไฟล์ ARM64/x86_64 ผ่าน. Actual APK ไม่รวม FFmpeg archive เดิม.
- Emu API 37 x86_64, 16,384-byte pages, RAM configured 2 GB: FFmpeg/ffprobe n7.1.5
  โหลดได้; สื่อจำลอง 2 วินาที MP4 มี H.264 video + AAC audio, MP3 ตรวจ codec ผ่าน.
- ยกเลิก FFmpeg งานจำลอง 60 วินาทีหลังประมาณ 1 วินาทีได้ return CANCEL และ ffprobe
  เรียกต่อได้. ปุ่มยกเลิกจริงระหว่าง probe หยุดและบันทึกไม่สำเร็จตามคาด.
- กดเริ่มใหม่หลังยกเลิกและดับจอระหว่าง probe สำเร็จ (5,697 ms).
  เป็นการดับจอช่วงสั้น; ไม่ใช่ผล Doze/foreground service/ดาวน์โหลดระยะยาว.
- Python 3.12.11, yt-dlp 2026.08.19 --version, QuickJS eval ผ่านบน Emu.
  ไม่ได้ทำ YouTube extraction, download หรือ EJS challenge.
- Host regression: Windows 34/34, Kotlin queue 6/6, native audit 3/3 รวม RELRO regression.
- หลักฐาน ignored: `build/android-audit/ffmpegkit-7.1.7/` มี success, manual-cancel,
  retry-screen-off JSON และ meminfo. APK ใหม่แยกชื่อ `ffmpegkit-probe.apk` จากรุ่นเดิม.
- ยังไม่ได้ทดสอบมือถือ ARM64, เครือข่ายหลุด, storage full, peak RAM/แบตเตอรี่/ความร้อน.
  ใบอนุญาต/corresponding source และ Android network containment ยังบล็อก consumer release.

APK debug ใหม่: ARM64 60,512,746 bytes (57.71 MiB), x86_64 62,394,837 bytes (59.50 MiB).
Cold start ตัวอย่างเดียว 2,824 ms; หลัง probe PSS 82,892 KiB / RSS 205,736 KiB.
ไม่ใช่ peak RAM หรือ baseline มือถือจริง; ยังไม่ได้วัดพลังงาน/ความร้อน.

## ผลก่อนเปลี่ยน FFmpeg (หลักฐานชุดเดิม)

## ทำและทดสอบแล้ว

| รายการ | ผลจริง |
|---|---|
| Source review | HEAD `c28b653`, เริ่มต้น clean; อ่าน AGENTS/SECURITY/SECURITY_REVIEW และ code/tests |
| Windows unit regression | 34/34 ผ่าน; ไม่เริ่ม Mac build/run |
| Kotlin queue/input/storage-commit rules | JVM JUnit 6/6 ผ่าน; ยังไม่ใช่คิว persistence บนมือถือในรอบเดิม |
| Host ELF/path audit tests | 2/2 ผ่าน |
| Debug builds | ARM64 และ x86_64 สำเร็จด้วย Gradle/JDK/SDK ที่มี |
| Built APK verification | native/EJS/yt-dlp/archive SHA, minSDK/ABI, permissions, APK v2 signature ผ่าน |
| 16 KB dependency gate | 10 failures ใน 514 ELF (5 ต่อ ABI); gate exit nonzero ตามคาด |
| Emulator UI | API 37 x86_64 / page size 16384 / configured RAM 2048 MB: ติดตั้ง/เปิดได้ |
| Runtime fail closed | แตะตรวจ → ข้อความ FFmpeg ไม่ผ่าน 16 KB ก่อนเตรียม/รัน native tools |
| Font scale | 1.0 และ 2.0 บน 360dp: ตัวอักษรขยายและเลื่อนถึงปุ่มได้; ยังไม่ใช่ full device accessibility audit |
| Architecture | update/check ผ่าน 3 diagrams; showcase deliver 9 checks; visual-check light/dark ผ่าน 4 desktop viewports |
| Perceptual review | ดู screenshot ทั้ง 3 diagram light/dark และหน้าต้นแบบบน emulator; ไม่มี overlap/cut action ที่ตรวจ |

สิทธิ์ actual APK มีเพียง signature permission ของ AndroidX สำหรับ receiver
ภายในแอป ไม่มี INTERNET, storage, all-files, notifications หรือ account permission.
ลายเซ็น debug ตรวจผ่าน ไม่ใช่ production signing / SourceStamp.

## ตัวเลขเบื้องต้น (debug / emulator เท่านั้น)

| ค่า | ที่วัดได้ |
|---|---|
| ARM64 APK | 77,367,306 bytes ≈ 73.78 MiB |
| x86_64 APK | 80,370,835 bytes ≈ 76.65 MiB |
| Cold launch emulator ครั้งแรกหลังติดตั้ง | `am start -W` TotalTime 4,998 ms |
| Cold launch หลัง force-stop เพื่อทดสอบ fontScale 2 | 2,832 ms; คนละเงื่อนไข ไม่เฉลี่ยรวม |
| PSS หลังปฏิเสธ 16 KB bundle | 64,032 KiB ≈ 62.53 MiB |
| RSS ณ ตัวอย่างเดียวกัน | 168,784 KiB ≈ 164.83 MiB |
| Battery / peak conversion RAM / thermal | ยังไม่ได้วัด |

ไม่มี sample distribution หรือค่าจากมือถือจริง. ไม่ใช้ค่าเหล่านี้กำหนดเป้าหมาย
ขนาด/เวลาเปิด/RAM/แบตเตอรี่ของ consumer release; native preparation/conversion
ยังไม่เริ่มบน emulator นี้เพราะ gate.

หลักฐานดิบใน ignored `build/android-audit/`: actual APK + `.verify.json`,
emulator logs, ui-before/ui-after/font2 XML/PNG. สรุปเครื่องตรวจใน
[evidence.json](evidence.json). checksum pins ของต้นทางใน `toolchain-candidate.json`.
ภาพคู่มือคัดลอกจาก screenshot ที่เห็นจริง ไม่ใช่ mockup.

## ยังไม่ได้ทดสอบ / เกณฑ์ก่อนเปิด downloader

| กรณี | ขั้นทดสอบที่จะต้องทำ | สถานะ |
|---|---|---|
| ARM64 4 KB / 16 KB, Android 10+ | versions, yt-dlp/EJS challenge, FFmpeg/ffprobe encoders | ไม่มีมือถือผ่าน ADB |
| MP4 รวมภาพ+เสียงจาก YouTube | public source test + ffprobe streams + MediaStore commit | Emu x86_64 ผ่าน; physical/queue ยังไม่ทำ |
| MP3 conversion จากคลิปจริง | codec/duration/playback + ไม่มี remote conversion | Emu x86_64 codec และ MediaStore ผ่าน; playback ยังไม่ทำ |
| Cancel | ระหว่าง DNS/download/FFmpeg/save; หยุด child group ก่อนปล่อย slot; partial cleanup | Emu notification/group ผ่าน; ยังไม่ครบทุก phase |
| Screen off / Doze / low memory | notification, native progress, system-stop recovery ไม่ auto network | Emu screen-off ช่วงสั้นผ่าน; Doze/low memory ยังไม่ทำ |
| Network loss/reconnect | timeout, bounded retry, cancel, restore explicit resume | ไม่ได้ทำ |
| Storage full | temp/full destination/provider failure; rollback app-owned URI; preserve user files | ไม่ได้ทำจริง |
| Force-stop/crash/relaunch | Room atomic state, pending MediaStore recovery, queue paused | JVM state rules ผ่านเท่านั้น |
| Private destinations | literal/IPv6/mixed DNS/rebinding/redirect/CDN/thumbnail/protocol bypass | DNS/IP pinning + redirects + CONNECT ผ่านขอบเขตที่รายงาน; bypass ยังไม่ครบ |
| RAM 2/3/4 GB หลาย Android/OEM | long jobs/heat/battery/native peak and startup samples | มีเพียง emulator 2 GB configured |
| Release update | same production signing key, preserve queue/output, revoke old URI behavior | ไม่มี release key/APK |

ไม่อ้างว่าโหลด/แปลงบนมือถือจริงสำเร็จ และไม่อ้างว่าปิด SSRF หรือ S3 ทั้งหมดแล้ว.
