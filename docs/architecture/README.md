# YT-DW · ระบบและการทำงาน

เปิด [ภาพรวมระบบ](system.html) และ [ลำดับดาวน์โหลด](download.html)
ในเว็บเบราว์เซอร์ หรือเปิดไฟล์ HTML ที่ดาวน์โหลดจาก repository.
Diagram เป็น HTML ไฟล์เดียว มี zoom, light/dark และ export.
เนื้อหาเป็นภาษาไทย; ปุ่มควบคุมของ Archify และ HTML locale ใช้ค่าเริ่มต้นอังกฤษ.

| ส่วน | โค้ดต้นทาง | หน้าที่ |
|---|---|---|
| หน้าจอ | `assets/ui/index.html`, `app.js`, `styles.css` | ลิงก์ รูปแบบ HH/MM/SS การตั้งค่า playlist/channel และรายการคิว |
| หน้าต่าง | `src/yt_dw/app.py` | เปิด local UI, ผูก WebChannel, จัด lifecycle และ smoke verification |
| Bridge | `src/yt_dw/desktop/bridge.py` | ตรวจ request, อ่านข้อมูล, เพิ่ม/เลื่อน/พัก/ต่อ/ลองใหม่/ยกเลิกคิว, save settings |
| กฎคิว | `src/yt_dw/core/queue.py` | snapshot, สถานะ, ตรวจงานซ้ำ, จำกัด 1–4 worker, restore งานค้างเป็นพัก |
| Worker | `src/yt_dw/services/worker.py` | QThread สำหรับ metadata, collection, ดาวน์โหลด และอัปเดต yt-dlp |
| Subprocess | `src/yt_dw/services/downloader.py` | สร้าง args, parse progress/files/errors, cancel process tree, ค้นเครื่องมือ |
| ตำแหน่งไฟล์ | `src/yt_dw/services/download_paths.py`, `resources.py` | Windows Downloads, migrate default เก่า, แยกข้อมูลผู้ใช้กับ resource frozen |
| เครื่องเล่น | `src/yt_dw/desktop/player.py`, `assets/ui/player.html` | YouTube embed ในโปรแกรม, seek/pause/close; แยกจาก privileged WebChannel |
| แพ็กเกจ | `scripts/build/` | spec เดียวสร้าง portable/single EXE, Inno installer, ZIP/checksum และ isolated verification |

## ทุกเส้นทางหลัก

1. **อ่านข้อมูล**: URL → Bridge → Worker → yt-dlp → compact metadata
   แสดงชื่อ ความยาว คุณภาพ และแทร็กเสียง. Playlist/channel อ่านรายการแบบ flat
   จำกัด 500 คลิปต่อครั้ง แล้วให้เลือกงานก่อนเพิ่มคิว.
2. **ดาวน์โหลด**: URL หนึ่งหรือหลายรายการ + ตัวเลือกของแต่ละงาน → QueueState.
   Scheduler เริ่มเฉพาะจำนวนที่อนุญาต. yt-dlp ใช้ Deno แก้ YouTube JavaScript;
   FFmpeg แปลง/รวมเสียงวิดีโอและตัดเวลา; ffprobe อ่านข้อมูลสื่อ.
   โหมดภาพปกเก็บ thumbnail; เสียงและวิดีโอเลือก format/quality/language ได้.
3. **ความคืบหน้า**: stdout → parse_event → Qt signal → Bridge → JS.
   คิวรวม notification ทุก 500 ms; จบงานตรวจไฟล์จริงก่อนรายงานสำเร็จ.
4. **หยุดและความผิดพลาด**: พักคิวหยุดเริ่มงานใหม่; ยกเลิกฆ่า process tree ของงาน.
   งาน error ลองใหม่ได้. เลื่อนลำดับได้เฉพาะรายการที่ยังรอ.
5. **บันทึกและกู้คืน**: `data/settings.json` เก็บ jobs, paused, concurrency,
   folder/default flag และ history สูงสุด 100. เปิดใหม่เปลี่ยนงานค้างเป็นพัก.
   ค่าปลายทางเดิมของงานที่เข้าคิวแล้วไม่เปลี่ยนตาม default ใหม่.
6. **พรีวิว**: ปุ่มเล่น → isolated native WebEngine → YouTube embed ผ่าน HTTPS.
   หน้า remote ไม่มี backend bridge; ปิด/ซ่อนเครื่องเล่นหยุดเล่นและลด polling.
7. **อัปเดตเครื่องมือ**: Worker เรียก yt-dlp `-U`; single EXE คัดลอกเครื่องมือ
   ที่อัปเดตได้ไว้ข้าง executable ก่อน และใช้สำเนานี้ครั้งต่อไป.
8. **แจกจ่าย**: run.py + src + assets → spec → portable; สำรอง/คืน user data
   ก่อน build. นำ tools พร้อม shared DLL + licenses → single EXE / ZIP / installer.
   ZIP allowlist ไม่รวมข้อมูลผู้ใช้. Installer per-user และ uninstall เก็บ user data.

## Hook สำหรับคนและ agent

`AGENTS.md` กำหนดให้แก้เนื้อหา Diagram ตามฟังก์ชันจริง.
`scripts/maintenance/architecture.py update` validate และ deliver ด้วย Archify
ก่อนเขียน manifest. `.githooks/pre-commit` ตรวจ **staged index** และ CI
ตรวจ checkout. source/spec/HTML ที่เปลี่ยนแต่ manifest ไม่ตรงทำให้ตรวจไม่ผ่าน.
Hash ยืนยันความใหม่และไฟล์ที่ส่งมอบ; ผู้พัฒนายังต้องตรวจความถูกต้องของเนื้อหา.
ไฟล์ JSON เป็น source ที่แก้ไข; HTML และ receipt เป็นผลลัพธ์ที่สร้างใหม่.
สคริปต์ปรับบรรทัด JSON เป็น LF ก่อนผูก checksum เพื่อให้ Windows และ Git index
ตรงกันแม้แก้ spec ด้วย editor ที่ใช้ CRLF.
