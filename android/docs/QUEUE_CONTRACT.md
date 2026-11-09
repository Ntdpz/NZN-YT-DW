# ข้อกำหนดร่วม Windows / Android

นำพฤติกรรมและกรณีทดสอบเดิมเป็นข้อกำหนด ไม่ import Python/Qt/Windows helper.
`core/` เป็น Kotlin JVM ไม่มี Android/Qt/network dependency; queue owner ต้อง
serialize ทุก mutation และ persist สำเร็จก่อนเริ่มงานจริง.

| ข้อกำหนด | หลักฐาน Windows ปัจจุบัน | Android |
|---|---|---|
| ตรวจซ้ำตาม video identity + ตัวเลือก รวม short/share/watch aliases | `test_queue.py:test_duplicates_and_pausing` | `aliasesDeduplicateButDifferentFormatsQueue` |
| จำกัด concurrency และ video เดียวกันไม่ทับซ้อน | `test_concurrency_and_same_video_alias_serialization` | รุ่นแรก 1 งาน รวม CANCELLING/SAVING ยังใช้ slot |
| เปิดใหม่เปลี่ยน active เป็น queued และ paused; terminal คงเดิม | `test_recovery_is_paused_and_preserves_terminal_states` | `restoredActiveWorkRequiresExplicitResume` |
| snapshot รายการสูงสุด 500 | `core/queue.py:add` | `boundsAndPause` |
| งานจำตัวเลือก/ปลายทางของตัวเอง | `test_download_paths.py` และ bridge persistence | `successRequiresStorageCommitAndRetryPreservesDestination` |
| ยกเลิกต้องหยุด process ก่อนปล่อย slot | `test_downloader.py` และ platform process tests | `cancelled()` ต้องยืนยันหยุดก่อน; ยังไม่ได้ต่อ OS scheduler |
| MP4 height cap ครอบคลุม combined fallback; MP3 แปลงด้วย FFmpeg | `test_downloader.py:test_height_cap_applies_to_combined_fallback`, `test_mp3_converts_audio` | Quality enum พร้อม; download args/real conversion ยังต้องทดสอบ |

สถานะ Android เพิ่ม SAVING เพื่อไม่รายงาน success ก่อน MediaStore/SAF commit:
QUEUED → RUNNING → PROCESSING → SAVING → SUCCESS.
ERROR/CANCELLED ลองใหม่ได้; CANCELLING รอหยุดจริง. Retry ห้ามสร้าง active duplicate.
Restore รอ resume ผู้ใช้ ไม่เริ่ม network บน launch/boot.

ข้อแตกต่างระยะต้น: รับเฉพาะ HTTPS YouTube video ID 11 ตัว ไม่รับ playlist/channel,
HTTP/general sites, audio languages/time range/thumbnail. มีเพียง MP4/MP3 และ
quality best/2160/1440/1080/720/480/360. Playlist/ช่อง/2 concurrent/thumbnail/
audio-video formats/language/HH MM SS/player/preview คงเป็น backlog ตามคำขอ.
Audio quality preset ต้องกำหนดแยกจาก video height ก่อน UI รุ่นแรก.
Input allowlist นี้ตรวจเพียงลิงก์เริ่มต้น ไม่ใช่ network egress protection.

ปัจจุบัน Android UI เพิ่ม/ยกเลิก/ลองใหม่ผ่าน `QueueStore` ที่ serialize mutation และ
เขียน `AtomicFile` ก่อนเผยแพร่ snapshot. `ACTION_SEND` รับข้อความแต่ไม่ auto-queue;
ลิงก์/ตัวเลือกอยู่ในพื้นที่แอป. MP3 แยกคุณภาพ `BEST / 192 / 128 kbps`; คุณภาพ
วิดีโอใช้เฉพาะ MP4. DownloadService เริ่ม start/processing/saving และ MediaStore SUCCESS แล้วในต้นแบบ.
Transaction copy รักษา active states; recovery ใช้เฉพาะโหลดจาก disk.
ถ้าไฟล์ commit แล้วก่อน cancel บันทึก SUCCESS พร้อม URI จริงแทนการซ่อนผลลัพธ์.
