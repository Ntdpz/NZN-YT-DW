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
| Worker | `src/yt_dw/services/worker.py` | QThread สำหรับ metadata/collection/download; Windows update บังคับ SHA256 |
| Subprocess | `src/yt_dw/services/downloader.py` | สร้าง args, parse progress/files/errors; platform.py หยุด tree/group และค้น bundled tools |
| ตำแหน่งไฟล์ | `src/yt_dw/services/download_paths.py`, `resources.py` | Downloads ของแต่ละ OS, Windows data เดิม / Mac Application Support, แยก state/resource |
| เครื่องเล่น | `src/yt_dw/desktop/player.py`, `assets/ui/player.html` | YouTube embed ในโปรแกรม, seek/pause/close; profile แยกจาก local UI ไม่มี privileged WebChannel |
| แพ็กเกจ | `scripts/build/` | spec เดียว Windows EXE / Mac .app; build/sign/notarize/DMG/ZIP scripts และ verification (Mac ยังไม่รัน) |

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
5. **บันทึกและกู้คืน**: Windows `data/settings.json`; Mac `~/Library/Application Support/YT-DW/settings.json` เก็บ jobs, paused, concurrency,
   folder/default flag และ history สูงสุด 100. เปิดใหม่เปลี่ยนงานค้างเป็นพัก.
   ค่าปลายทางเดิมของงานที่เข้าคิวแล้วไม่เปลี่ยนตาม default ใหม่.
6. **พรีวิว**: ปุ่มเล่น → isolated native WebEngine → YouTube embed ผ่าน HTTPS.
   หน้า remote ไม่มี backend bridge; ปิด/ซ่อนเครื่องเล่นหยุดเล่นและลด polling.
7. **อัปเดต**: Windows Worker อ่าน official HTTPS metadata/checksum, บังคับ SHA256 ก่อน atomic replace และเก็บ unique backup; ไม่เรียก `-U`/plugin. Single EXE ใช้ persistent tool copy. Mac เปิด Releases ให้ผู้ใช้แทนที่ทั้ง .app; ไม่แก้ signed bundle.
8. **แจกจ่าย**: run.py + src + assets → spec → portable; สำรอง/คืน user data
   ก่อน build. นำ tools พร้อม shared DLL + licenses → single EXE / ZIP / installer.
   ZIP allowlist ไม่รวมข้อมูลผู้ใช้. Installer per-user และ uninstall เก็บ user data.

## Hook สำหรับคนและ agent

`.github/workflows/macos.yml` ใช้ shared build scripts บน native arm64 Mac.
Manual dispatch เลือก build อย่างเดียวด้วย `run_verification=false` ได้;
checksum/architecture/minimum OS/license guards ยังทำงาน และ PR ยังทดสอบ.
ไม่มีการ upload ตัวแอป/DMG/ZIP หรือสร้าง Release; เก็บเฉพาะรายงาน.
เส้นทาง runtime และการแจกจ่ายใน Diagram ไม่เปลี่ยนจากตัวเลือก build นี้.

`AGENTS.md` กำหนดให้แก้เนื้อหา Diagram ตามฟังก์ชันจริง.
`scripts/maintenance/architecture.py update` validate และ deliver ด้วย Archify
ก่อนเขียน manifest. `.githooks/pre-commit` ตรวจ **staged index** และ CI
ตรวจ checkout. source/spec/HTML ที่เปลี่ยนแต่ manifest ไม่ตรงทำให้ตรวจไม่ผ่าน.
Hash ยืนยันความใหม่และไฟล์ที่ส่งมอบ; ผู้พัฒนายังต้องตรวจความถูกต้องของเนื้อหา.
ไฟล์ JSON เป็น source ที่แก้ไข; HTML และ receipt เป็นผลลัพธ์ที่สร้างใหม่.
สคริปต์ปรับบรรทัด JSON เป็น LF ก่อนผูก checksum เพื่อให้ Windows และ Git index
ตรงกันแม้แก้ spec ด้วย editor ที่ใช้ CRLF.

## เส้นทางและขอบเขตใหม่สำหรับ Mac/Security

- `services/platform.py` → Finder/absolute Windows helpers, new process session และ cancel group; `resources.py` → immutable bundled resources / persistent DATA. Windows ไม่ย้าย settings หรือ queue เดิม. Mac frozen ไม่ค้น PATH หรือเครื่องมือข้าง .app.
- `services/network.py` → per-job loopback HTTP/CONNECT proxy → resolve ทุก connection → ปฏิเสธถ้ามี address ไม่เป็น public → connect checked numeric IP. yt-dlp และ FFmpeg HTTP(S) ใช้ proxy; headers/cookies/TLS bytes ไม่ถูกบันทึกหรือถอดรหัส. Backend ปิด plugin/config และตรวจ control characters.
- `desktop/network.py` ตรวจ remote requests/thumbnail redirects, deny downloads; UI/player ใช้คนละ off-the-record profile และ deny permissions. WebEngine DNS precheck ยังไม่ pin Chromium DNS; non-HTTP tool traffic ยังไม่ใช่ OS sandbox. S3 ยังมีงานทดสอบ/ออกแบบเหลือ ห้ามสรุปว่าป้องกัน SSRF ครบ.
- `services/updater.py` → Windows SHA256-required stage → backup → atomic install, error/cancel เก็บ executable เดิม; updater บังคับ proxy แม้ NO_PROXY/system bypass. Mac ไม่มี component updater. Hash จาก publisher ไม่ใช่ independent signature.
- `vendor/macos-dependencies.json`, `scripts/dev/macos_dependencies.py` → archive/hash/Mach-O validation → FFmpeg source build → build receipt/codec check → shared PyInstaller spec → .app → Developer ID → notarize/staple → DMG/ZIP/checksum → verification. Mac build/sign/notarize ยังไม่ได้ execute ในรอบนี้.
- Diagram authored content เป็นภาษาไทย; Archify Viewer controls และ html lang ใช้ English fallback ตาม renderer. สถานะ/receipt/visual inspection ปัจจุบันอยู่ใน MACOS_PREPARATION_RESULTS.md.
