# YT-DW Android · APK ทดลองดาวน์โหลด

สถานะ 2 ตุลาคม 2026: **ต้นแบบสำหรับทดสอบ ยังไม่แจกผู้ใช้ทั่วไป**.
วางลิงก์หรือแชร์จาก YouTube, เลือก MP4/MP3 และคุณภาพ, เพิ่มคิว แล้วกดเริ่ม
ดาวน์โหลดทีละงานได้. รวมภาพกับเสียง/แปลง MP3 บนเครื่อง และบันทึกลง
Download/YT-DW ผ่าน MediaStore. ไม่ต้องติดตั้ง Python, FFmpeg หรือ Termux เพิ่ม.

Emu x86_64 / API 37 / 16 KB ผ่านคิว MP4 และ MP3 ขณะดับหน้าจอ และยกเลิกจาก
notification. **ยังไม่ทดสอบบนมือถือ ARM64 จริง**. ใบอนุญาต/corresponding source,
security/device matrix และ Android target SDK ยังบล็อก release.
อ่าน [ผลทดสอบ](docs/RESULTS.md) และ [ผลตรวจเครื่องมือ](docs/FEASIBILITY.md).

## ทดลอง APK ที่สร้างไว้ในเครื่อง

ไฟล์ ARM64: `../build/android-audit/artifacts/yt-dw-arm64-queue-download-probe.apk`.
ไฟล์ Emu x86_64: `../build/android-audit/artifacts/yt-dw-x86_64-queue-download-probe.apk`.
เป็น debug signature เท่านั้น ยังไม่เผยแพร่ GitHub. เป้าหมาย Android 10+/ARM64
ยังต้องยืนยันด้วยการทดสอบเครื่องจริง. ไม่ใช้ APK เก่า offline-probe ที่ปฏิเสธ FFmpeg.

1. คัดลอก ARM64 APK ไปมือถือทดสอบ แล้วเปิดจากแอปจัดการไฟล์. หากระบบถาม
   ให้อนุญาตติดตั้งจากแอปที่ใช้เปิด APK; หลังติดตั้งปิดสิทธิ์นี้ได้.
2. เปิด **YT-DW ทดสอบเครื่องมือ** วางลิงก์ YouTube หรือแชร์มายังแอป.
   เลือก MP4/MP3 และคุณภาพ แล้วแตะ **เพิ่มลงคิว**; เพิ่มหลายรายการได้.
3. แตะ **เริ่มดาวน์โหลดคิว**. Android 13+ จะถามสิทธิ์แจ้งเตือน.
   ถ้าปฏิเสธ ระบบอาจซ่อน notification ใน drawer แม้งานยังทำอยู่.
4. ดูสถานะในคิวหรือ notification; ใช้ **ยกเลิกงาน** เพื่อหยุดงานปัจจุบัน.
   งานผิดพลาด/ยกเลิกใช้ **เพิ่มกลับเข้าคิว** แล้วกดเริ่มอีกครั้ง.
5. ไฟล์สำเร็จอยู่ใน `Download/YT-DW`. ชื่อมีรหัสสุ่ม ไม่เขียนทับไฟล์เดิม.
   เมื่อเปิดใหม่ งานที่ค้างพักไว้และต้องกดเริ่มเอง; Android/OEM อาจหยุดแอปได้.

ต้นแบบจำกัด stream ละ 250 MiB, งานละ 20 นาทีระหว่างขั้น/อ่านไฟล์ และ
การเรียก FFmpeg ครั้งละ 60 วินาที. เตรียมเครื่องมือต้องมีที่ว่างเกิน 700 MB
และต้องเผื่อไฟล์ต้นทาง/ผลลัพธ์เพิ่ม. ยังไม่มี custom folder ผ่าน SAF, playlist
หรือ player. ไม่ขอสิทธิ์เข้าถึงไฟล์ทั้งหมด, cookie/บัญชี หรืออ่าน clipboard เบื้องหลัง.

**ดูผลตรวจเครื่องมือ** มี offline probe และปุ่มดาวน์โหลดคลิปตัวอย่างแยกจากคิว.
การตรวจสื่อจำลองอยู่ในพื้นที่แอป; ปุ่มบันทึก/ดาวน์โหลดตัวอย่างสร้างไฟล์ใหม่ใน
Downloads. ไม่ลบ Downloads หรือ backup ของผู้ใช้.

การอ่านข้อมูลและดาวน์โหลดยังติดต่อ YouTube/CDN แม้แปลงไฟล์ในมือถือ.
พรีวิวในรุ่นถัดไปจะติดต่อ YouTube เช่นกัน.

ภาพจาก emulator ไม่ใช่มือถือจริง:

![ผลดาวน์โหลด MP4 และ MP3 จากปุ่มตัวอย่าง](docs/assets/sample-download-passed.png)

![หน้าคิวรุ่นดาวน์โหลด](docs/assets/queue-download-open.png)

## สำหรับผู้พัฒนา

JDK ที่พบ: `D:/Android/Android Studio/jbr` (21.0.10).
SDK ที่พบ: `C:/Users/admin/AppData/Local/Android/Sdk`, platform 34/36.1,
build-tools 34/35/36. ไม่พบ AVD ก่อนเริ่ม; สร้าง AVD ทดสอบแยกใน ignored build.
ค่า SDK เก็บใน ignored `local.properties`; แก้ให้ตรงเครื่องเมื่อ clone ใหม่.

PowerShell จาก root repository (เครื่อง build เท่านั้นที่ต้องมี JDK/SDK/Python):

```powershell
.venv/Scripts/python.exe android/scripts/ffmpegkit.py --abi arm64-v8a
$env:JAVA_HOME = 'D:/Android/Android Studio/jbr'
Set-Location android
./gradlew.bat :core:test :app:assembleDebug --no-daemon --console=plain
```

Gradle wrapper 8.13 ตรวจ JAR/distribution SHA256; AGP 8.9.2 / Kotlin 2.1.20 /
Compose BOM 2025.03.01 ตรึงเวอร์ชัน. Native pin manifest แยกต่อ ARM64/x86_64;
provisioner ตรวจ hash ก่อนวางไฟล์. ไม่มีการดาวน์โหลด/อัปเดตเครื่องมือจากมือถือ.
`init-audit --checkout ...` ใช้เฉพาะสร้างหลักฐานจาก clean pinned checkout
ที่ผู้พัฒนาตรวจ ไม่ใช่คำสั่งอัปเดตเครื่องมือ.

APK output: `app/build/outputs/apk/debug/app-debug.apk`.
สร้าง x86_64 สำหรับ emulator ด้วย provision `--abi x86_64` แล้ว build
`-PprobeAbi=x86_64`; assets manifest เปลี่ยนตาม ABI จึงต้อง provision ARM64
กลับก่อน build ARM64 รอบถัดไป. อย่าใช้ x86_64 APK เพื่อยืนยัน ARM64.

ตรวจ actual APK และ gate จาก root:

```powershell
.venv/Scripts/python.exe -m unittest discover -s android/scripts -p 'test_*.py' -v
.venv/Scripts/python.exe android/scripts/verify_probe.py android/app/build/outputs/apk/debug/app-debug.apk --sdk C:/Users/admin/AppData/Local/Android/Sdk --java 'D:/Android/Android Studio/jbr/bin/java.exe'
.venv/Scripts/python.exe android/scripts/tools.py gate
.venv/Scripts/python.exe scripts/maintenance/architecture.py check
```

`gate` ต้องออกด้วย nonzero จน native/license/network/device gates ผ่าน.
release tasks ถูกบล็อก. กุญแจ debug ใช้ของ Android tooling นอก repository;
ยังไม่มี production keystore หรือ release signing setup.
ไม่ commit APK, native binaries, local.properties, queue/user data หรือ signing keys.

## งานก่อนรุ่นสำหรับผู้ใช้ทั่วไป

ยืนยัน ARM64 จริง/หลาย Android, network loss/storage full, current target SDK
และ timeout, corresponding source/licenses และ SAF โดยไม่ขอ all-files access.
คิว/foreground notification/MediaStore มีต้นแบบแล้ว แต่ยังไม่ผ่านทุก release gate.
ดู [ข้อกำหนดคิวร่วม](docs/QUEUE_CONTRACT.md),
[แผนแยก UI/queue/engine/storage/scheduler](docs/IMPLEMENTATION.md)
และ [แผนภาพ Android](../docs/architecture/android.html).

รุ่นจริงและ preview จะยังติดต่อ YouTube/เว็บไซต์/CDN แม้แปลงไฟล์ในมือถือ.
ไม่รับประกันว่า Android/OEM จะให้โหลดต่อทุกครั้งเมื่อหยุดแอป.
Playlist/ช่อง/2 งานพร้อมกัน/thumbnail/รูปแบบเพิ่มเติม/ภาษาเสียง/HH MM SS/
player/isolated preview เป็นระยะถัดไปตามโจทย์เดิม.
