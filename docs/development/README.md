# พัฒนา YT-DW

โค้ดหลักอยู่ใน `src/yt_dw` แยกกฎคิว เครื่องมือดาวน์โหลด และหน้าต่าง Qt
ออกจากกัน รูปแบบ build ทั้งสามใช้ `scripts/build/application.spec` ร่วมกัน
เพื่อลดโอกาสที่ฟีเจอร์หรือไฟล์ runtime จะแตกต่างกัน

Security เป็นงานหลักควบคู่กับ maintain และ optimize:
อ่าน [Security policy และงานที่ต้องตรวจต่อ](../../SECURITY.md) ก่อนแก้ networking,
player, bridge, subprocess, path หรือ dependencies. ให้คงการแยกสิทธิ์และตรวจ
input แม้มีต้นทุนด้านขนาด/ความเร็ว. วัด RAM/CPU/เวลาเปิดโปรแกรมบนเครื่องหลาย
สเปกต่อไป; ระหว่างนี้ห้ามอ้างผลทดสอบบนเครื่องเดียวว่าใช้ได้ดีทุกสเปก.

```text
YT-DW/
├── src/yt_dw/          app.py, resources.py, core/, services/, desktop/
├── assets/             ui/, tokens.css
├── vendor/             tools/, dependencies.json
├── scripts/            build/, dev/, maintenance/
├── tests/              unit/, ui/, integration/
├── docs/               คู่มือผู้ใช้, architecture/, development/
├── .githooks/          ตรวจ Diagram ก่อน commit
├── build/              cache, รายงานทดสอบ, สำรองข้อมูลผู้ใช้
└── dist/               โปรแกรมและไฟล์แจกจ่าย
```

## เริ่มพัฒนา

Windows 10/11 x64, Python 3.10+ และ Node.js สำหรับสร้าง Diagram

```powershell
./Setup.ps1
git config core.hooksPath .githooks
.venv/Scripts/python.exe run.py
.venv/Scripts/python.exe -m unittest discover -s tests/unit -v
./Build.ps1
./Build-Release.ps1 -ReleaseDirectory dist/release
.venv/Scripts/python.exe scripts/build/verify_release.py dist/release
```

`Setup.ps1` ติดตั้ง Python dependencies และใช้เครื่องมือใน `vendor/tools`.
FFmpeg แบบ shared ต้องมี DLL ทั้งชุดข้าง executable; ห้ามคัดลอกเฉพาะ exe.
ดูเวอร์ชัน แหล่งที่มา และ checksum ใน `vendor/dependencies.json`.
ไฟล์ Python entry point `run.py` และคำสั่ง PowerShell ที่ root เป็นทางเข้า
ที่สั้น; ขั้นตอนจริงอยู่ใน `scripts`.

เมื่อแก้ `assets/ui/icon.svg` ให้สร้าง `assets/ui/app.ico` ใหม่ก่อนบิลด์ Windows ใช้คำสั่งเหล่านี้สำหรับชุด Portable ZIP:

```powershell
.venv/Scripts/python.exe scripts/dev/make_icon.py
./Build.ps1
.venv/Scripts/python.exe scripts/build/package_release.py dist/portable --portable-only
.venv/Scripts/python.exe scripts/build/verify_release.py dist/portable --zip-only
```

## เปลี่ยนฟังก์ชัน

อ่าน [ภาพรวมและลำดับงาน](../architecture/README.md) และ `AGENTS.md`.
แก้ JSON ต้นฉบับตามพฤติกรรมจริง แล้วรัน architecture.py update.
Git hook และ CI ตรวจความใหม่ของ Diagram ด้วย checksum ของ source.
Archify ต้องติดตั้งใน `.codex/skills/archify` หรือกำหนด `ARCHIFY_HOME`.

## ขนาดและการใช้ทรัพยากร

FFmpeg/ffprobe ใช้ DLL ร่วมกัน ลดส่วนซ้ำ. ไม่รวม Qt debug pak และ QML UI
ที่โปรแกรมไม่ได้ใช้ แต่เก็บ DLL ที่ WebEngine ต้องใช้และ software OpenGL.
เครื่องที่มี logical CPU ไม่เกิน 4 เริ่มที่ 1 งานดาวน์โหลดเมื่อยังไม่มีค่าบันทึก.
การตั้งค่าที่ผู้ใช้เลือกเองคงเดิม. เครื่องเล่นหยุด polling เมื่อซ่อน;
คิวรวมการอัปเดตทุก 500 ms. WebEngine ยังเป็นส่วนใหญ่ของโปรแกรมและใช้ RAM
ตามคลิป/หน้าเว็บ; ไม่รับรองสเปกทุกเครื่องจากการทดสอบบนเครื่องเดียว.

## ทำความสะอาด

`scripts/maintenance/clean_generated.py` แสดงรายการไฟล์ generated ที่ทราบว่าเก่า
ก่อนลบจริงด้วย `--apply`. ทำเมื่อไม่มี build หรือ verification รันอยู่.
สคริปต์ตรวจขอบเขต path และ checksum ของไฟล์ผู้ใช้ก่อน/หลัง; เก็บสำรองข้อมูล
และ release ก่อนหน้าไว้. ใน single EXE เก็บ FFmpeg DLL หนึ่งชุดใน tools/
ตัดสำเนาที่ dependency scanner เพิ่มซ้ำไว้ที่ archive root.

## macOS Apple Silicon

ใช้ source และ packaging spec ร่วมกับ Windows. อ่าน [MACOS.md](MACOS.md) สำหรับสถานะจริง, dependency lock, Mac runner, build/test/sign/notarize และข้อจำกัดที่ยังไม่ได้ตรวจ.
