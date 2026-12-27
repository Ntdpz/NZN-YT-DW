# Security และความเป็นส่วนตัว

YT-DW ต้องช่วยให้ผู้ใช้ดาวน์โหลดและแปลงสื่อในเครื่อง โดยไม่ต้องอัปโหลดไฟล์
ไปยังเว็บแปลงไฟล์. Security เป็นข้อกำหนดในการออกแบบ พัฒนา และ optimize.
ห้ามแลกการแยกสิทธิ์ การตรวจ input หรือการตรวจ dependency กับความเร็ว/ขนาด.

## ขอบเขตที่ต้องบอกผู้ใช้

- หน้าจอหลักและการแปลงไฟล์ทำงานในเครื่อง.
- การอ่านข้อมูล ดาวน์โหลด ภาพปก และพรีวิวติดต่อเว็บต้นทาง/CDN;
  การอัปเดตติดต่อ GitHub Releases ของแอปหรือเครื่องมือ. โปรแกรมไม่ได้ทำให้ผู้ใช้ไม่ระบุตัวตน.
- เครื่องเล่นฝัง YouTube ใช้บริการและสคริปต์ของ YouTube แม้อยู่ในหน้าต่างโปรแกรม.
- Windows `data/settings.json`; Mac `~/Library/Application Support/YT-DW/settings.json` เก็บคิว ลิงก์ ตำแหน่งไฟล์ และประวัติในเครื่อง.
  อย่าส่งไฟล์นี้หรือ log ทั้งชุดโดยไม่ตรวจข้อมูลส่วนตัวก่อน.

## สิ่งที่ตรวจจากโค้ดรอบนี้แล้ว

| ขอบเขต | การป้องกันปัจจุบัน | หลักฐาน |
|---|---|---|
| หน้าจอ local | CSP จำกัด script เป็น local/qrc, ปิด connect/object; navigation รับเฉพาะ index.html | `assets/ui/index.html`, `src/yt_dw/app.py` |
| เครื่องเล่น remote | แยก QWebEnginePage ไม่มี privileged WebChannel; จำกัด frame navigation เป็น HTTPS YouTube และปิด JS popup | `src/yt_dw/desktop/player.py` |
| ข้อมูลจากต้นทาง | แสดงชื่อ/ข้อความผ่าน textContent; innerHTML ที่พบเป็น SVG คงที่ | `assets/ui/app.js` |
| URL/ตัวเลือก | ตรวจ scheme, credentials, ขนาด URL และรูปแบบตัวเลือก; URL อยู่หลัง -- | `src/yt_dw/services/downloader.py` |
| เรียกเครื่องมือ | ส่ง argument list ให้ subprocess ไม่ผ่าน shell; ignore config และปิด plugin ของ yt-dlp | `src/yt_dw/services/downloader.py` |
| เปิดผลดาวน์โหลด | revealFile ตรวจรายการที่บันทึกและเปิด Explorer/Finder เพื่อเลือกไฟล์ ไม่เรียกไฟล์สื่อเป็นโปรแกรม | `src/yt_dw/desktop/bridge.py` |
| Dependency สำหรับ build | ระบุ upstream/version/SHA256 และตรวจไฟล์ที่ดาวน์โหลด | `vendor/dependencies.json`, `scripts/dev/fetch_tools.py` |
| แจกจ่าย | ZIP ใช้ allowlist ไม่รวม data/Downloads; installer เป็น per-user | `scripts/build/` |

นี่เป็นการตรวจโค้ดเฉพาะขอบเขต ไม่ใช่ penetration test หรือหลักฐานว่าปลอดช่องโหว่.
Checksum ยืนยันว่าไฟล์ตรงกับรุ่นที่ระบุ; ไม่ทดแทนการตรวจความน่าเชื่อถือของ upstream.

## อัปเดตตัวแอป Windows

เริ่มตรวจทั้ง NZN-YT-DW และ yt-dlp เมื่อผู้ใช้กด **ตรวจสอบอัปเดต**. การตรวจอ่านข้อมูลรุ่นเท่านั้น ส่วนคำสั่งติดตั้งใช้ผลตรวจล่าสุดและเริ่มเมื่อผู้ใช้ยืนยัน. Local WebChannel ส่งคำสั่งตรวจ
และยืนยันเท่านั้น. Backend เลือกไฟล์ตามรูปแบบที่รันอยู่จาก latest stable ของ
`Ntdpz/NZN-YT-DW`, จำกัด URL และ redirect เป็นปลายทาง GitHub ที่อนุญาต
ผ่าน public-IP egress proxy และใช้ TLS validation ตามปกติ. ตรวจขนาดและ
SHA-256 จาก `SHA256SUMS.txt` พร้อมเทียบ GitHub digest เมื่อมี. ทั้งสองแหล่ง
อยู่ภายใต้ความเชื่อถือ GitHub และบัญชีผู้เผยแพร่เดียวกัน.

ตัวช่วยที่มากับแอปตรวจ hash ซ้ำหลังแอปปิด. Inno Setup ใช้ตำแหน่งติดตั้งเดิม.
Portable ZIP ตรวจชื่อ, ไฟล์ซ้ำ, ชนิด, ขนาดและชุดไฟล์ก่อนสลับไฟล์โปรแกรม.
ตัวช่วยรอการยืนยันจากหน้าหลักของเวอร์ชันที่คาดไว้ และคืนไฟล์ Portable หากเปิดไม่สำเร็จ.
ตำแหน่งข้อมูลคิวและไฟล์นอกชุดโปรแกรมอยู่ในตำแหน่งเดิม.
ตัวช่วยเปิดเฉพาะแพ็กเกจแอปที่ยืนยันและโปรแกรมที่ติดตั้งผ่าน argument list.

ตรวจแล้วใน unit tests: เลือกไฟล์ทั้งสามแบบ, เปรียบเทียบเวอร์ชัน, ปฏิเสธ
release URL/hash ที่ไม่ตรง, SHA-256 ผิด, เส้นทาง ZIP ที่ไม่ปลอดภัย และคืนไฟล์
เมื่อการเปิดรุ่นใหม่ล้มเหลว. การตรวจผ่าน GitHub จริงเลือกไฟล์ที่ถูกต้องของ
v3.2.0 ด้วยเวอร์ชันต่ำจำลองผ่าน Qt. ทดสอบตัวช่วยจาก Portable ZIP จริงแล้วทั้ง
การเปิดใหม่และการคืนไฟล์หลังจงใจให้เปิดรุ่นใหม่ไม่สำเร็จ พร้อมตรวจคิวและไฟล์ดาวน์โหลด.
การตรวจแพ็กเกจ v3.2.2 ในเครื่องผ่านการติดตั้งซ้ำที่ path เดิมของ Installer
และการสลับไฟล์พร้อมเปิดใหม่ของ Single EXE พร้อมตรวจการถอนการติดตั้งและข้อมูลผู้ใช้.
ขั้นตอนทดสอบจากแอปรุ่นก่อนผ่าน Release
ที่เผยแพร่จริงอยู่ใน `AGENTS.md`. การลงลายเซ็นอิสระ และการจำลอง
ไฟดับระหว่างสลับไฟล์ เป็นการตรวจแยกในอนาคต.

## งาน Security ที่ต้องทำต่อ

### พรีวิวอัตโนมัติในหน้าดาวน์โหลด

ตรวจจาก diff แล้วว่าเมื่อวางหรือแก้ลิงก์คลิป YouTube หน้าจอเรียกคำสั่ง
`analyze` ผ่าน bridge เดิม และละผลของลิงก์ที่ผู้ใช้แก้ไปแล้ว ข้อมูลจากต้นทาง
แสดงผ่าน `textContent` เครื่องเล่นเริ่มหลังผู้ใช้กดเล่นและยังอยู่ใน page แยก
โดยไม่มี WebChannel ของหน้าหลัก การอ่านข้อมูลและดาวน์โหลดยังต้องเข้าถึง
ต้นทาง/CDN ส่วนการเล่นต้องเข้าถึง YouTube การแปลงไฟล์ทำในเครื่อง

รอผลตรวจจริงเรื่องพรีวิวเมื่อเปลี่ยนลิงก์ การซ่อนและพักเครื่องเล่นเมื่อเลื่อน
หรือเปิดกล่องตั้งค่า และการแยก WebChannel ใน Qt จากผู้ใช้

ลำดับนี้เป็นแผนงาน ยังไม่ได้อ้างว่าดำเนินการครบ:

1. **ปิดช่องทางจากเว็บเข้าถึงเครื่อง**: ทดสอบ remote frame, popup, navigation,
   download request, file://, camera/microphone และสิทธิ์อื่นที่แอปไม่ต้องใช้.
   กำหนด denial ชัดเจนและแยก profile/cookie ของ player เมื่อทำ hardening.
2. **Input และ subprocess**: เพิ่ม regression cases สำหรับ URL/ชื่อไฟล์/metadata
   ที่มี HTML, control characters และ command-like text; ตรวจขอบเขต output/temp.
   ไม่เพิ่ม custom shell command, --exec หรือการเปิดไฟล์ดาวน์โหลดอัตโนมัติ.
3. **อัปเดตและ supply chain**: ทดสอบไฟล์ checksum ผิด อัปเดตขาดตอน และ recovery;
   ตรวจกลไก upstream updater ก่อนเปลี่ยน. ทบทวน security advisories ของ Qt,
   Chromium, yt-dlp, FFmpeg, Deno และ Python ตามเวอร์ชันจริงก่อน release.
4. **ความเป็นส่วนตัว/เครือข่าย**: วัด request ของ idle/analyze/download/player/update,
   ระบุปลายทางที่จำเป็นและข้อมูลที่ส่ง. ตรวจ thumbnail URL, redirect และการเข้าถึง
   local/private network; ห้ามอ้างว่าป้องกัน SSRF หรือ tracking ครบก่อนทดสอบ.
   ห้ามเพิ่ม telemetry, cookie import หรืออ่าน credential โดยไม่แจ้งและให้ผู้ใช้เลือก.
5. **Media ที่ไม่น่าเชื่อถือ**: ตรวจ malformed media และ resource exhaustion;
   ประเมินการจำกัดทรัพยากร/แยก process โดยไม่ตัด codec หรือ software rendering.
6. **ก่อนแจกจ่าย**: รันทดสอบ security ที่ได้รับผลกระทบพร้อม functional tests,
   ตรวจข้อมูลส่วนตัวในแพ็กเกจ, checksum และสถานะ dependency. พิจารณา code signing
   เป็นงานแยก; ห้ามแสดงว่ามี signature ถ้ายังไม่ได้ลงนาม.

## แจ้งปัญหา

รายงานเวอร์ชันและขั้นตอนทำซ้ำให้ผู้ดูแล repository. อย่าแนบรหัสผ่าน cookie,
token, URL ส่วนตัว หรือ settings/log ที่ยังไม่ได้ลบข้อมูลส่วนตัว.

## สถานะ macOS preparation / hardening

ดู [สถานะติดตาม S1–S3](docs/development/SECURITY_REVIEW.md) และ
[ผลที่ตรวจจริง](docs/development/MACOS_PREPARATION_RESULTS.md). แพตช์นี้ปิด
plugin อัตโนมัติและแทน `-U` ด้วย Windows SHA256-required update + backup.
Mac ใช้การอัปเดตทั้งแอปเพื่อไม่เปลี่ยน signed bundle. HTTP(S) download proxy
บล็อก IP ภายในในทุก connection; thumbnail/player request ตรวจ DNS ด้วย interceptor.
ยังไม่ถือว่าปิด S3 ครบ เพราะ non-HTTP tool protocols และ Chromium DNS rebinding
ยังไม่มีหลักฐานการป้องกันเต็มขอบเขต. ไม่มี LAN bypass ใน UI.
Mac build, Developer ID, Hardened Runtime, notarization และ quarantine verification
เตรียมสคริปต์แล้วแต่ยังไม่ได้รันบน Mac. ห้ามอ้างว่ามี signed Mac release.
