# Security code review · 2026-10-02

ตรวจ source revision `0687e7bde56ccd86bd61f518fadb360b1642ed3b` และ
yt-dlp bundled version `2026.08.19`. ผลด้านล่างเป็นการตรวจเดิมก่อนแพตช์ runtime. ดูสถานะติดตามด้านท้ายสำหรับ working tree macOS preparation.
ตรวจ Qt/UI, WebChannel, input, subprocess, files, dependency bootstrap,
packaging และ updater พร้อมการทดสอบเฉพาะจุด. ไม่ใช่ penetration test เต็มรูปแบบ,
การตรวจช่องโหว่ของทุก dependency หรือการรับรองว่าปลอดภัยทั้งหมด.

## Findings ที่ควรแก้

### S1 · Medium · yt-dlp โหลด plugin โดยไม่ต้องเลือกเปิดในแอป

ตำแหน่ง: `src/yt_dw/services/downloader.py:59` และ
`src/yt_dw/services/worker.py:27`.

base_command ใช้ `--ignore-config` แต่ไม่ได้ใช้ `--no-plugin-dirs`.
คำสั่งอัปเดตก็ไม่ได้ปิด plugin. นี่เป็นคนละกลไกกัน: plugin Python ใน directory
ที่ yt-dlp ค้นหาสามารถถูก import ใน process ที่มีสิทธิ์ของผู้ใช้.

**ยืนยัน:** คัดลอก exe ไป temporary directory และวาง extractor plugin จำลอง
ใน executable-relative plugin directory. plugin เขียนเพียง marker ใน directory
ทดสอบ. ใช้ arguments ปัจจุบันกับการวิเคราะห์ URL loopback ที่ปฏิเสธการเชื่อมต่อ:
marker ถูกสร้างและ debug output ระบุว่า import AuditProbeIE.
เพิ่ม `--no-plugin-dirs` ในคำสั่งทดสอบแล้ว marker ไม่ถูกสร้าง.
`--list-extractors` อย่างเดียวไม่ trigger plugin ใน probe แรก จึงไม่ได้ใช้ผลนั้น
เป็นหลักฐานว่าการโหลด plugin ถูกปิด.

**ขอบเขตความเสี่ยง:** ต้องมี plugin ถูกติดตั้ง/วางในตำแหน่งที่ค้นหาไว้ก่อน.
ไม่ได้พิสูจน์ว่าลิงก์วิดีโออย่างเดียวทำให้รัน Python ได้ และไม่มี privilege escalation.

**แก้:** ปิด plugin ทุกเส้นทาง analyze/collection/download/update และเพิ่ม
regression test ด้วย benign plugin. ฟีเจอร์ของ YT-DW ปัจจุบันไม่ได้เปิดให้ใช้ plugin.
ดู [upstream plugin documentation](https://github.com/yt-dlp/yt-dlp#plugins).

### S2 · Medium · updater ยอมติดตั้งเมื่อข้อมูล checksum ขาด

ตำแหน่ง: `src/yt_dw/services/worker.py:27` เรียก `yt-dlp -U` โดยตรง.
ตรวจ [source ของ updater รุ่นที่ใช้](https://github.com/yt-dlp/yt-dlp/blob/2026.08.19/yt_dlp/update.py#L419):
เมื่อ checksum asset หาย/ไม่มีรายการตรงกัน updater เตือนแล้วให้ checksum=None.
ใน update method จะบล็อก automatic restart แต่ยังเขียนและเปลี่ยน executable.
การเรียกเครื่องมือครั้งถัดไปของ YT-DW จึงใช้ executable นั้นได้.

**ยืนยัน:** ทดสอบเฉพาะ AST ของ Updater.update จาก pinned upstream source
ใน temporary directory โดยใช้ byte payload จำลองและ mock network/variant.
checksum=None → ติดตั้ง payload; checksum ผิด → ปฏิเสธ; checksum ถูก → ติดตั้ง.
ไม่ได้เรียก self-update กับเครื่องมือจริงและไม่ได้ดาวน์โหลด executable ใหม่.
source SHA256: `a976de1515fe7ca80a3d436cfcfa6535a675fff277908e2b806f601a607294a6`.

**ขอบเขตความเสี่ยง:** เป็นกรณีข้อมูล checksum ขาด; ปกติ upstream มี checksum.
TLS ยังทำงาน. ไม่ได้แปลว่าทุก update ข้าม verification หรือพบ binary อันตราย.
เป็นช่องว่างจากข้อกำหนดให้การอัปเดต fail closed เมื่อยืนยันไฟล์ไม่ได้.

**แก้:** ทำ update transaction ที่บังคับ expected SHA256 ก่อนเปลี่ยนไฟล์,
ใช้ official HTTPS source, ปิด plugin และมี recovery/rollback.
ทดสอบ missing/mismatch/interrupted update ก่อนปล่อย patch.
Hash จาก publisher ยังไม่แทนการตรวจความน่าเชื่อถือ/signature ของ publisher.

### S3 · Medium · ไม่มีขอบเขตปลายทางเครือข่าย

ตำแหน่ง: `src/yt_dw/services/downloader.py:40`, compact_collection และ
`assets/ui/app.js:190` สำหรับ thumbnail.

validate_url รับ HTTP/HTTPS ที่มี hostname แต่ไม่แยก public, loopback, private,
link-local. ภาพปกจาก metadata รับ HTTPS host ใดก็ได้. ปลายทางของ redirect
และ media URL ที่ extractor สร้างไม่ได้ถูกตรวจด้วย policy ของแอป.

**ยืนยัน:** validator รับ 127.0.0.1, 192.168.1.1 และ 169.254.169.254.
ทดสอบ analyze โดยใช้ HTTP server loopback จำลอง: server ได้รับ GET จริง.
ไม่ได้ติดต่อ router, LAN จริง หรือ cloud metadata service.

**ขอบเขตความเสี่ยง:** แอป desktop ไม่ใช่ server ที่เปิดรับ request จากอินเทอร์เน็ต.
ต้องมีผู้ใช้/ข้อมูลที่แอปยอมรับเริ่ม request. รองรับ localhost อาจเป็นการใช้งาน
ที่ตั้งใจได้ จึงต้องกำหนด policy ก่อนบล็อก. ผลนี้ยังไม่พิสูจน์การดึง credential,
DNS rebinding หรือการ exfiltrate ข้อมูลภายในไปอินเทอร์เน็ต.

**แก้:** default สำหรับ public download ควรจำกัด private/link-local และจัดการ
DNS/redirect/media/thumbnail ทุกชั้น. หากต้องใช้ LAN ให้เป็นการเลือกอย่างชัดเจน.
แยก localhost fixtures ของการทดสอบออกจาก policy production.
การตรวจ hostname ของลิงก์แรกอย่างเดียวไม่เพียงพอ.

## ข้อควรเสริมที่ไม่ใช่ remote exploit ที่พิสูจน์แล้ว

- **Windows helper lookup:** `downloader.py:249` เรียก taskkill และ
  `desktop/bridge.py:340` เรียก explorer ด้วย basename. ใช้ absolute system path
  เพื่อลดการเลือก helper ผิดจาก search path. ต้องมี local planting/search-path
  manipulation; ไม่ได้พิสูจน์การโจมตีจากเว็บอย่างเดียว.
- **Player profile:** runtime ยืนยันว่าหน้าจอหลักกับ player ใช้ profile เดียวกัน,
  แต่เป็น off-the-record และ NoPersistentCookies. ควรแยก player profile เพื่อแยก
  cookie/cache ใน session. ไม่พบหลักฐานว่าใช้ cookie ของ Chrome/Edge หรือเก็บ
  cookie ลงดิสก์ใน default profile นี้.
- **Control characters:** URL ที่มี NUL ผ่าน validator แต่ subprocess ไม่ยอมรับ.
  ควรปฏิเสธที่ backend ก่อนเริ่มงานเพื่อให้ error ชัดเจน; ไม่พบ command execution.

## การป้องกันที่ทดสอบผ่าน

- 21 unit tests ผ่าน รวม URL scheme, credentials และ literal query/argument.
- title/author ที่เป็น HTML attack string แสดงเป็น text; ไม่มี element หรือ script
  ถูกสร้างจาก title. javascript: thumbnail ไม่ถูกกำหนดเป็น src.
- CSP ของ local UI บล็อก data: script ที่ทดสอบ.
- Main UI ปฏิเสธ remote navigation; player ปฏิเสธ fake YouTube domain และ file frame.
- Player ไม่มี WebChannel. Default profile เป็น off-the-record, cookie ไม่ persistent.
- Production downloader ใช้ argument list ไม่ใช้ shell; URL อยู่หลัง --,
  options มี allowlist, config ถูก ignore, TLS verification ไม่ถูกปิดในโค้ดแอป.
- Bootstrap ตรวจ pinned SHA256; ZIP allowlist ไม่รวม data/Downloads และ installer
  เป็น per-user. ข้อนี้มาจาก source review และ release checks ก่อนหน้า.

หลักฐานการทดสอบสรุปอยู่ใน [security-audit.json](security-audit.json).
raw logs อยู่ใน `build/security-audit` และไม่ใช้ข้อมูลส่วนตัวจริงในการ probe.
ควรทำแพตช์ S1/S2 ก่อน แล้วออกแบบ network policy ของ S3 พร้อมทดสอบฟีเจอร์เดิม.

## ติดตามแพตช์ macOS preparation · 2026-10-02

ยืนยัน findings จากโค้ด HEAD `2c52503` ก่อนแก้ ไม่อาศัยรายงานเดิมอย่างเดียว.

| ประเด็น | การเปลี่ยนแปลง | หลักฐานและงานที่เหลือ |
| --- | --- | --- |
| S1 plugin | ทุก analyze/collection/download ใช้ shared `--no-plugin-dirs`; updater ใหม่ไม่ execute yt-dlp | benign real plugin positive control vs production ผ่านบน Windows; ไม่อ้างว่าทดสอบ Mac |
| S2 checksum ขาด | เลิก `-U`; Windows official HTTPS metadata + exact required SHA256, same-directory staging, unique backup, atomic replace; Mac update ทั้งแอป | missing/mismatch/cancel/interrupted replace tests ผ่าน; ไม่ได้ self-update/download-install executable จริง; publisher signature/transaction crash recovery ยังต้องตรวจ |
| S3 internal network | backend ปฏิเสธ private/literal/control chars; HTTP(S) proxy resolve ทุก connection และ connect checked IP; browser request interceptor ตรวจ thumbnail/redirect | real yt-dlp redirect fixture ไป loopback ไม่ถึง private endpoint, mixed DNS และ pinned-connect tests ผ่าน. **แก้บางส่วน ยังไม่ปิด finding**: WebEngine DNS rebinding/non-HTTP tool protocols ยังต้องทำต่อ |
| helpers/process | absolute Windows Explorer/taskkill; Mac `/usr/bin/open -R`, kill process group including FFmpeg | Windows process/queue cancellation ผ่าน; Mac OS tests ยังไม่ได้รัน |
| player profile | UI และ player คนละ off-the-record profile; deny permissions/downloads; player ไม่มี bridge | Windows live inline player/isolation/seek/pause/expand ผ่าน; Mac Hardened Runtime/JIT/playback รอตรวจ |

Network proxy ไม่ถอด TLS, ไม่ปิด sandbox/TLS และไม่มีการอ่าน cookie ของ browser.
ไม่มี production env/CLI switch เปิด LAN; test processes inject loopback policy
อย่างชัดเจนเฉพาะ fixtures. Source/tool hash ไม่รับรองว่า dependency ไม่มีช่องโหว่.
ข้อมูล evidence ใหม่เก็บใน `build/test-results/security-regression.json` และ
[MACOS_PREPARATION_RESULTS.md](MACOS_PREPARATION_RESULTS.md). Historical
security-audit.json ยังเป็นหลักฐานของ source เดิม ไม่ถูกเขียนทับให้เป็นผลแพตช์.
