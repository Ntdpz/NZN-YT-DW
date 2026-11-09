# ขอบเขตและลำดับงาน Android

ต้นแบบล่าสุดเชื่อม Compose/QueueStore กับ DownloadJobEngine และ DownloadService
แล้ว. ผู้ใช้เพิ่มคิวและกดเริ่มเอง; service เตรียมเครื่องมือที่ตรวจ checksum, ทำงาน
ครั้งละหนึ่งรายการ, บันทึก phase ลง AtomicFile ก่อนแสดงผ่าน StateFlow, และแจ้ง
สถานะ/ยกเลิกใน notification. รับ ACTION_SEND โดยไม่อ่าน clipboard เบื้องหลัง.
OwnedPythonProcess ใช้ session/group ของงานเพื่อหยุด Python และลูก QuickJS.
ผล Emu แยกใน RESULTS.md; ยังไม่มีผลมือถือ ARM64 จริงหรือ SAF.

แบ่ง module/package รุ่นดาวน์โหลดดังนี้:

| ส่วน | ความรับผิดชอบ |
|---|---|
| UI / ViewModel | Thai Compose, paste ที่ผู้ใช้สั่ง, ACTION_SEND ยืนยันก่อนเข้าคิว, accessibility |
| queue core + repository | `QueueStore` ใช้ AtomicFile/Mutex สำหรับต้นแบบ; ประเมิน Room migration เมื่อต่อ scheduler |
| engine | pinned immutable tool install, argument builder, bounded events, native supervisor/process group |
| network broker/policy | TLS คงเดิม, endpoint validation ทุกชั้น; deny bypass protocols; fixtures เฉพาะ test |
| storage | app-owned per-job temp, quota/errors, MediaStore.Downloads IS_PENDING, SAF content URI |
| scheduler | single owner, foreground lifetime/notification/stop reasons; queue events ไม่ผูก Activity |

`core/PublicDestination.kt` ตรวจ URL HTTPS, public DNS ทุกคำตอบและ redirect.
`core/PinnedHttpsDownloader.kt` ใช้ผล resolution ไปต่อ IP ที่ตรวจแล้วโดยตรง,
ใช้ hostname เดิมกับ SNI/TLS verification, จำกัดขนาดไฟล์ และลบเฉพาะ part file
ที่ตนสร้างเมื่อผิดพลาด. Instrumented test บน Emu ดึง robots.txt ผ่าน HTTPS จริง
และปฏิเสธ loopback; จึงเปิด INTERNET สำหรับ diagnostic นี้. `MediaPlanner.kt`
เลือกเฉพาะ direct HTTPS stream และ MP4/H.264+AAC หรือ audio สำหรับ MP3.
`LoopbackConnectProxy.kt` กัก HTTP CONNECT ของ yt-dlp ด้วย token และ checked IP;
`YtDlpMetadataProbe.kt` ตรวจ hash ของเครื่องมือ, ปิด config/plugin,
ตั้ง Python socket guard และ self-test ก่อนดึง metadata. Instrumented test
ดึงคลิปสาธารณะหนึ่งคลิป รวม MP4/แปลง MP3 และบันทึก MediaStore สำเร็จบน Emu.
DownloadJobEngine เชื่อม planner/download/FFmpeg เข้าคิวและ MediaStore แล้ว.
ยังไม่อ้างว่าป้องกัน SSRF ครบทุกทางหรือใช้ได้บนมือถือ ARM64.
กรณี cancel หลัง commit ต้องเก็บ SUCCESS พร้อม URI ไม่ซ่อนไฟล์ที่บันทึกแล้ว.

MediaStore: Android 10+ สร้างรายการไฟล์ของแอปใน Downloads พร้อม IS_PENDING,
copy และปิด stream ให้เสร็จจึง commit; rollback เฉพาะ URI ที่งานสร้างเมื่อเกิด
พื้นที่ไม่พอ/ยกเลิก. ไม่ขอ READ/WRITE_EXTERNAL_STORAGE หรือ MANAGE_EXTERNAL_STORAGE
สำหรับการสร้างสื่อของแอป. เลือกปลายทางอื่นด้วย ACTION_OPEN_DOCUMENT_TREE และ
persistable URI permissions; provider/revoked permission/ชื่อซ้ำต้องทดสอบ.
Android 11+ จำกัดการเลือก Download root และบาง directory ผ่าน SAF;
default Downloads ใช้ MediaStore แยกจาก custom tree.
[MediaStore](https://developer.android.com/training/data-storage/shared/media),
[SAF](https://developer.android.com/training/data-storage/shared/documents-files).

งานยาวเริ่มจาก user action โดย service/scheduler แยก Activity. ประเมิน direct
foreground service กับ UIDT บน API 34+ หลังแยก download/convert และวัดเวลา.
Android 12+ จำกัดการเริ่ม FGS จาก background, Android 13+ จัดการ notification
permission, Android 14+ type permissions, Android 15+ เมื่อ target 35 มี dataSync/
mediaProcessing time budget; implement onTimeout + persist checkpoint + stopSelf.
Android 16 long-running WorkManager ใช้ job quota; ไม่ใช้ WorkManager เพื่ออ้าง
ข้ามข้อจำกัด. ไม่มี auto network restart จาก boot/restore และไม่ขอ battery
optimization bypass เป็นค่าเริ่มต้น. ระบบ/OEM ยังหยุดแอปได้แม้ notification อยู่.
[FGS limits](https://developer.android.com/develop/background-work/services/fgs/timeout),
[long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running).

App consumer target SDK ต้องเลือก/ตรวจใหม่จากเอกสารปัจจุบัน ไม่คง target 34
ของ offline probe เพื่อหลีกเลี่ยงข้อจำกัด background. Android 10+ และ ARM64
เป็นเป้าหมายจน native bundle และ device matrix ผ่านจริง.

ก่อน release: ผ่าน native/security/device tests, collect license/source artifacts,
release keystore นอก Git/backup ปลอดภัย, APK signed ด้วยกุญแจเดิม, signature +
SHA256 + install/update preserving queue tests. เผยแพร่ GitHub Releases เฉพาะ APK
ที่ผ่าน พร้อม checksums/source/licenses/README/screenshots. ไม่ publish probe.
ไม่มี telemetry, ads, cookies/accounts, background clipboard หรือ tool self-update.


ข้อจำกัด scheduler ของ debug ล่าสุด: ใช้ target/compile 34 ตาม SDK ที่มี,
service dataSync แบบผู้ใช้เริ่ม ไม่ sticky และไม่มี boot receiver. จำกัด job
20 นาทีแบบ cooperative, metadata 120 วินาที, local conversion 60 วินาที,
stream ละ 250 MiB. ขั้นต่อไปต้องเลือก target SDK ปัจจุบันพร้อม onTimeout
และ budget ของแต่ละ Android; bounded debug นี้ไม่ใช่หลักฐานผ่าน Android 15+
timeout policy. ถ้าปิดระบบแจ้งเตือน Android อาจไม่แสดงรายการใน drawer.
Queue restore ยังคงพัก ไม่เริ่มเครือข่ายเอง.
