# NZN-YT-DW · ระบบและการทำงาน

เปิด [ภาพรวมระบบ](system.html) และ [ลำดับดาวน์โหลด](download.html)
ในเว็บเบราว์เซอร์ หรือเปิดไฟล์ HTML ที่ดาวน์โหลดจาก repository.
Diagram เป็น HTML ไฟล์เดียว มี zoom, light/dark และ export.
ชื่อหน้าต่าง Qt และชื่อในรายการแอป Windows คือ NZN-YT-DW ส่วนเวอร์ชันแสดงในเมนูตัวเลือกและใน DisplayVersion ของ Windows.
Windows ใช้ Inno AppId, ตำแหน่งติดตั้ง และชื่อไฟล์ Release เดิมสำหรับการอัปเดตทับตำแหน่งเดิม.
เนื้อหาเป็นภาษาไทย; ปุ่มควบคุมของ Archify และ HTML locale ใช้ค่าเริ่มต้นอังกฤษ.

Android แยกใน [ต้นแบบ Android](android.html): ณ 2026-10-02 มีคิว Compose,
offline native probe และ instrumented network/media diagnostic ที่ผ่านบน Emu;
ยังไม่มีเส้นทางดาวน์โหลดที่ผู้ใช้เริ่มจากคิวในแผนภาพ.
`android/core/src/` → queue state/input/options, `android/app/src/main/java/` →
Compose/ViewModel/OfflineProbe, `android/scripts/` → SHA/ELF/archive/APK verification.
offline probe เก็บ synthetic media ใน noBackupFilesDir; network diagnostic
ใช้ YouTube/CDN จริงและ MediaStore test เขียนไฟล์ใหม่ลง Download/YT-DW.
release gate ยังบล็อก license/source, ARM64 physical และ scheduler/security checks.
SAF/foreground scheduler/network containment ที่ครอบคลุมเป็นงานขั้นต่อไป ดู
`android/docs/FEASIBILITY.md` และ `android/docs/IMPLEMENTATION.md`.
architecture hook ครอบคลุม Kotlin, Gradle/wrapper, manifest, native hash pins
และ build/verification scripts ของ Android พร้อม diagram ทั้งสาม.

| ส่วน | โค้ดต้นทาง | หน้าที่ |
|---|---|---|
| หน้าจอ | `assets/ui/index.html`, `app.js`, `styles.css` | หน้าจอกว้างแบ่งเป็นสามคอลัมน์: รางขั้นตอนซ้าย (1 วางลิงก์ → 2 เลือกประเภทไฟล์ → 3 ดาวน์โหลด), พื้นที่กลางแสดงทีละขั้น ตรวจรูปแบบลิงก์ก่อนออกจากขั้น 1 พร้อมปุ่มย้อนกลับ/ถัดไป/ดาวน์โหลดคงที่ด้านล่างและข้อความตอบรับที่เห็นได้ทุกขั้น, และคิวจริงพร้อมความคืบหน้ารายไฟล์ด้านขวา. หน้าจอแคบใช้แท็บ "ดาวน์โหลด"/"ผลดาวน์โหลด" และไม่สลับแท็บเอง. เมนูตัวเลือกรวมพรีวิว เพลย์ลิสต์ ตัวเลือกไฟล์ ที่เก็บ และอัปเดต. ขั้นถัดไปถูกเปิดหลังวางลิงก์ที่ถูกต้องเท่านั้น. |
| ธีมเดสก์ท็อป (สีเขียว) | `assets/tokens.css`, `assets/ui/styles.css` | โทนเขียวกรมท่าและสีเขียวอ่อน. โหมดมืดตาม `prefers-color-scheme`. ข้อผิดพลาดและงานสำเร็จยังใช้ข้อความควบคู่สี. |
| หน้าต่าง | `src/yt_dw/app.py` | เปิด local UI, ผูก WebChannel, จัด lifecycle และ smoke verification |
| โลโก้เดสก์ท็อป | `assets/ui/icon.svg`, `scripts/dev/make_icon.py`, `assets/ui/app.ico`, `scripts/build/application.spec` | หัวแอปและหน้าต่าง Qt อ่าน SVG โทนเขียวในเครื่อง สคริปต์สร้าง ICO หลายขนาดจาก SVG เดียวกัน แล้ว PyInstaller ฝัง ICO ใน Windows EXE |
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
   เพลงเลือก "ฝังปกและข้อมูลเพลง" ได้: yt-dlp `--embed-metadata --embed-thumbnail`,
   แปลงปกเป็น PNG แล้ว FFmpeg crop จัตุรัส (`ThumbnailsConvertor` postprocessor args)
   ก่อนฝัง. Backend ปฏิเสธ embed กับวิดีโอ/ภาพปก/WAV และค่าที่ไม่ใช่ bool; ปกยังโหลดจาก
   CDN เดิมผ่าน egress proxy ไม่มี network path ใหม่. ถ้าติ๊กบันทึกภาพปกด้วยจะเก็บ PNG ไว้ข้างไฟล์.
   Tag เพลงใช้ `--parse-metadata` (`MUSIC_TAGS`): date = `release_year` ถ้ามี (ไม่มีใช้ปีที่อัปโหลด),
   album_artist = ศิลปินคนแรก, ลบ description/synopsis. album/artist มาเฉพาะเมื่อ YouTube ส่งให้
   (ลิงก์ music.youtube.com หรือช่อง "- Topic"); คลิปทั่วไปได้ชื่อช่องเป็น artist และไม่มี album.
   ชื่อไฟล์โหมดนี้ `MUSIC_NAME` = "ศิลปิน - ชื่อเพลง [id]" ถ้ามี artist ไม่งั้น "ชื่อคลิป [id]";
   ไฟล์ที่เคยโหลดด้วยชื่อเดิมจะไม่ถูกจับโดย `--no-overwrites` จึงอาจได้ไฟล์ซ้ำชื่อใหม่.
   ยังไม่มีเลขแทร็ก เพราะ YouTube ไม่ส่งมาให้.
3. **ความคืบหน้า**: stdout → parse_event → Qt signal → Bridge → JS.
   คิวรวม notification ทุก 500 ms แถบรายไฟล์แสดงเปอร์เซ็นต์ขณะโหลดและใช้ลายเฉียงคงที่เมื่อรอข้อมูลความคืบหน้า กำลังแปลง หรือกำลังหยุด จบงานตรวจไฟล์จริงก่อนรายงานสำเร็จ ตัวกรอง พักคิว และเครื่องมือดูรายละเอียดอยู่ในจัดการรายการ.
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
   ZIP allowlist ไม่รวมข้อมูลผู้ใช้. โหมด `--portable-only` สร้าง ZIP และ checksum จากชุด portable
   แล้วใช้ `--zip-only` ตรวจ checksum แตก ZIP และทดสอบเปิดแอปกับตัดไฟล์ตัวอย่างในเครื่อง.
   Installer per-user และ uninstall เก็บ user data.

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
- `assets/ui/index.html`, `assets/ui/app.js` → เวอร์ชันจาก Python บนหน้าหลักและกล่องยืนยันรุ่นเดิม/ใหม่; คำสั่งตรวจและติดตั้งผ่าน local WebChannel ไปที่ `desktop/app_update.py`. การตรวจและดาวน์โหลดอยู่ใน QThread และเริ่มติดตั้งได้เมื่อไม่มี worker ทำงาน พร้อมบันทึกคิวก่อนส่งงานให้ตัวช่วย.
- `services/app_update.py` → ตรวจ latest stable ของ repository ผ่าน HTTPS/public-IP proxy → จับคู่ registry/รูปแบบแพ็กเกจ → ตรวจ SHA256SUMS และ GitHub digest เมื่อมี → staging ใกล้ตำแหน่งติดตั้ง. ถ้าเครือข่าย, ขนาดไฟล์ หรือ hash ผิด ให้แอปเดิมเปิดอยู่.
- `scripts/build/update_helper.py` → รอ process เดิมปิดและตรวจ hash ซ้ำ → เรียก Inno กับ path เดิมหรือสลับเฉพาะ EXE/โฟลเดอร์โปรแกรมของ Portable → เปิดใหม่และรอ handshake จาก local UI. Portable เก็บไฟล์เดิมไว้ใน `.yt-dw-backup-*` แล้วคืนไฟล์เมื่อสลับหรือเปิดใหม่ไม่สำเร็จ. `data` และ Downloads อยู่นอกชุดที่สลับ. ถ้ากู้คืนติดสิทธิ์หรือไฟล์ถูกล็อก ให้เก็บ backup และรายงานตำแหน่ง. macOS ใช้การแทนที่ bundle ด้วยตนเอง.
- `vendor/macos-dependencies.json`, `scripts/dev/macos_dependencies.py` → archive/hash/Mach-O validation → FFmpeg source build → build receipt/codec check → shared PyInstaller spec → .app → Developer ID → notarize/staple → DMG/ZIP/checksum → verification. Mac build/sign/notarize ยังไม่ได้ execute ในรอบนี้.
- Diagram authored content เป็นภาษาไทย; Archify Viewer controls และ html lang ใช้ English fallback ตาม renderer. สถานะ/receipt/visual inspection ปัจจุบันอยู่ใน MACOS_PREPARATION_RESULTS.md.

Android media replacement: `LocalMediaEngine.kt` เรียก FFmpegKit 7.1.7 JNI ด้วย argument arrays,
สร้าง session ID ก่อนเริ่มและยกเลิกเฉพาะ session; รอ native completion และ log drain ก่อน parse ffprobe JSON.
`ffmpegkit.py` ตรวจ AAR SHA256, ELF LOAD/RELRO 20 ไฟล์สอง ABI แล้ว provision Python/QuickJS
แยกจาก FFmpeg archive เดิมที่ไม่ผ่าน. Gradle ตรวจ AAR hash ก่อน build; actual APK verifier
ตรวจ native pins/permissions. OfflineProbe บันทึก receipt เฉพาะพื้นที่แอป.
`core/PublicDestination.kt` → `PinnedHttpsDownloader.kt` ตรวจ DNS ทุกคำตอบแล้ว
ต่อ checked numeric IP พร้อม SNI/TLS, revalidate redirect, เขียนเฉพาะ app temp;
`MediaPlan.kt` เลือก direct HTTPS format. `LoopbackConnectProxy.kt` กัก HTTPS
CONNECT ของ `YtDlpMetadataProbe.kt` ด้วย token + checked IP; Python guard
ปฏิเสธ direct socket ใน process และ self-test ก่อนเริ่ม. Instrumented test
บน Emu ครอบ metadata → media streams → FFmpegKit → ffprobe → MediaStore.
INTERNET ใช้ metadata/media ที่ผู้ใช้เริ่มและ diagnostic; DownloadService เชื่อมคิวแล้ว
แต่ยังไม่มี physical ARM64 result.
ผล Emu ผ่านสื่อจำลอง/cancel/retry/dับจอช่วงสั้น ไม่ใช่ downloader หรือ ARM64 device validation.

หน้าหลัก Android ล่าสุด: `MainActivity.kt` รับ ACTION_SEND text/plain แล้วตรวจลิงก์ก่อนแสดง,
ผู้ใช้เลือก MP4/MP3 และคุณภาพก่อนเพิ่มคิว. `QueueStore.kt` ครอบ `core/Queue.kt`
ด้วย Mutex และ AtomicFile; เขียนสำเร็จก่อนอัปเดตหน้าจอ. เปิดแอปใหม่กู้คืน
งานค้างเป็น paused; ถ้าอ่านไฟล์เสียหยุดโดยไม่เขียนทับ. ใช้ singleton owner และ StateFlow
ร่วมกับ service; transaction copy ไม่กู้คืน RUNNING เป็น QUEUED ระหว่างทำงาน.

`DownloadsWriter.kt` บันทึกเฉพาะไฟล์ต้นทางในพื้นที่แอปลง MediaStore.Downloads
ด้วย IS_PENDING; commit หลังเขียนและปิด stream สำเร็จ, หากผิดพลาดลบเฉพาะ
URI ใหม่ที่ invocation นั้นสร้าง. หน้าตรวจเครื่องมือมีปุ่มบันทึก MP4/MP3 จำลอง
เพื่อทดสอบ storage จริงบน Emu; ยังไม่มีการดาวน์โหลดจากเว็บ.

`core/PublicDestination.kt` ตรวจ HTTPS, ผล DNS ทุก address และ redirect ด้วย
unit tests แต่ยังไม่มีเส้น egress ที่ใช้ค่านี้กับ socket; แผนภาพจึงยังไม่วาด
การเชื่อมระหว่างนโยบายกับ downloader. อย่าอ่านผล tests ว่าบล็อก SSRF จริงแล้ว.

Android queue download: `background/DownloadService.kt` เริ่มจากปุ่มใน Activity
เป็น dataSync foreground service, START_NOT_STICKY, notification cancel แบบ
immutable PendingIntent. `DownloadJobEngine.kt` ทำ metadata → bounded pinned
HTTPS → local FFmpeg/ffprobe → MediaStore; QueueStore บันทึกทุก phase ก่อนแสดง.
ยกเลิกคง slot CANCELLING จน worker จบ; ถ้า storage commit เสร็จก่อน cancel
ให้บันทึก SUCCESS พร้อม URI จริง. `OwnedPythonProcess.kt` ใช้ setsid + receipt/go
handshake ก่อนรัน yt-dlp, ส่ง signal ไปกลุ่มที่แอปสร้างรวม QuickJS ไม่ผ่าน shell.
SampleDownloadProbe ยังเป็น diagnostic แยกจากคิว; ปุ่มปิดระหว่าง service ทำงาน.
ต้นแบบจำกัดแต่ละ stream 250 MiB และ job 20 นาที (ตรวจระหว่างขั้น/อ่านไฟล์),
FFmpeg call 60 วินาที. target 34 ยังต้องยกระดับ compiler/target/onTimeout
ก่อน consumer release; ไม่รับประกันต่อเนื่องเมื่อ Android/OEM หยุดแอป.

Service lifetime: คง busy จน onDestroy และส่ง stopForeground/stopSelf บน
Main dispatcher เพื่อไม่ให้ stopSelf ของรอบเก่าทำลายคิวรอบใหม่; ลดการอัปเดต
notification ของ prep เป็นต่อ phase แทนทุก log.
