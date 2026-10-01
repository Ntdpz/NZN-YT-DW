# พัฒนา YT-DW

คู่มือนี้สำหรับผู้ที่ต้องการรันจาก source หรือสร้างชุด Windows เอง ผู้ใช้ทั่วไปเลือกไฟล์เดียว ZIP หรือตัวติดตั้งได้จาก [Releases](https://github.com/Ntdpz/YT-DW/releases)

## เครื่องมือที่ใช้

- Windows 64 บิต และ Python 3.10+ รุ่นที่ทดสอบ: Python 3.10.11
- PySide6 6.11.2 และ PyInstaller 6.22.3 ตาม `requirements.txt`
- yt-dlp, FFmpeg / ffprobe และ Deno เป็น executable แยก
- หน้าจอ HTML/CSS/JavaScript, Qt WebChannel และฟอนต์ Noto Sans Thai ที่รวมไว้

ไม่มีเซิร์ฟเวอร์ ฐานข้อมูล หรือไฟล์ `.env` ที่ต้องตั้งค่า

## รันจาก source

```powershell
git clone https://github.com/Ntdpz/YT-DW.git
cd YT-DW
```

ติดตั้ง [FFmpeg](https://www.gyan.dev/ffmpeg/builds/) และ [Deno](https://github.com/denoland/deno/releases) ให้เรียกใช้ได้จาก PATH หรือวาง `ffmpeg.exe`, `ffprobe.exe` และ `deno.exe` ในโฟลเดอร์ `tools`

```powershell
powershell -ExecutionPolicy Bypass -File .\Setup.ps1
.\.venv\Scripts\python.exe main.py
```

Setup สร้าง virtual environment ติดตั้งแพ็กเกจ และคัดลอกเครื่องมือจาก PATH เมื่อพบ ถ้ายังไม่มี yt-dlp จะดาวน์โหลดจาก upstream พร้อมตรวจ SHA256 หากเครื่องมืออื่นยังขาดจะหยุดพร้อมแจ้งชื่อเครื่องมือ

## สร้างชุด Windows

ปิด YT-DW ที่รันจาก `dist` ก่อน แล้วใช้:

```powershell
powershell -ExecutionPolicy Bypass -File .\Build.ps1
```

ผลลัพธ์: `dist\YT-DW\YT-DW.exe` ย้ายหรือแจกจ่ายทั้งโฟลเดอร์พร้อม `_internal`, `tools` และเอกสารลิขสิทธิ์ Build สำรอง `data` กับ `Downloads` ของ portable เดิมไว้ใน `build\user-data-วันเวลา` และนำกลับหลังสร้างสำเร็จ

ชุดแจกจ่ายใหม่ต้องแยกข้อมูลใช้งานออกจากโปรแกรม: อย่ารวม `data`, `Downloads`, คิว ประวัติ หรืองานทดสอบของเครื่องผู้สร้าง การเปิดครั้งแรกจะสร้างข้อมูลของผู้ใช้ใหม่เอง

### สร้างไฟล์เดียว ZIP และ Installer

ติดตั้ง [Inno Setup](https://jrsoftware.org/isdl.php) ก่อน จากนั้นใช้:

```powershell
powershell -ExecutionPolicy Bypass -File .\Build-Release.ps1 -InnoCompiler 'C:\Program Files\Inno Setup 7\ISCC.exe'
```

ผลลัพธ์ใน `dist\release`: `YT-DW-Single-x64.exe`, `YT-DW-Windows-x64.zip`, `YT-DW-Setup-x64.exe` และ `SHA256SUMS.txt` เวอร์ชันอยู่ใน `packaging/version-info.txt` กับ `packaging/installer.iss`

แบบไฟล์เดียวใช้ PyInstaller onefile รวม Qt และเครื่องมือทั้งหมดไว้ใน executable และแยกออกในโฟลเดอร์ชั่วคราวเมื่อเปิด ข้อมูลเก็บข้าง executable ส่วนไฟล์ดาวน์โหลดใช้ QStandardPaths.DownloadLocation ของ Windows จึงควรวางไว้ในโฟลเดอร์ที่เขียนได้ การอัปเดต yt-dlp จะเก็บเครื่องมือที่อัปเดตไว้ใน `tools` ข้างโปรแกรม

Installer ติดตั้งเฉพาะผู้ใช้ปัจจุบันใน `%LOCALAPPDATA%\Programs\YT-DW` พร้อม Start Menu shortcut ไม่ต้องใช้สิทธิ์ผู้ดูแลระบบ และไม่ลบ `data` หรือ `Downloads` เมื่อถอนการติดตั้ง

ตรวจชุดแจกจ่ายด้วย `.\.venv\Scripts\python.exe packaging\verify_release.py` ซึ่งแตก ZIP เปิดทั้งสามแบบ อ่านเวอร์ชันเครื่องมือ และทดสอบติดตั้ง/ถอนการติดตั้งในโฟลเดอร์ทดสอบแยก

## ตรวจสอบ

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_*.py
.\.venv\Scripts\python.exe tests\visual_check.py
.\.venv\Scripts\python.exe tests\end_to_end.py
.\.venv\Scripts\python.exe tests\queue_end_to_end.py
.\.venv\Scripts\python.exe tests\preview_player_check.py
```

การทดสอบหน้าจอใช้ Qt จริง ผลลัพธ์อยู่ใน `tests\artifacts` การทดสอบเครื่องเล่นเชื่อมต่อ YouTube จริง สำหรับ `end_to_end.py`, `queue_end_to_end.py` และ `video_recovery.py` ต้องเตรียม MP4 ใน `tests\artifacts\youtube` ก่อน เช่นสร้างคลิปทดสอบด้วย FFmpeg:

```powershell
New-Item -ItemType Directory -Path tests\artifacts\youtube -Force
.\tools\ffmpeg.exe -y -f lavfi -i testsrc2=size=640x360:rate=30 -f lavfi -i sine=frequency=440:sample_rate=44100 -t 20 -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac tests\artifacts\youtube\sample.mp4
```

ดูเงื่อนไขเพิ่มเติมในไฟล์ทดสอบและ [ผลการทดสอบ](../TEST_RESULTS.md)

## โครงสร้าง

| ไฟล์ | หน้าที่ |
| --- | --- |
| `main.py` | หน้าต่าง Qt และ worker |
| `queue_bridge.py` / `queue_model.py` | คิว การทำงานพร้อมกัน และการกู้คืน |
| `downloader.py` | yt-dlp / FFmpeg และการยกเลิก process |
| `preview_player.py` / `ui/player.html` | เครื่องเล่น YouTube แบบ inline แยกจาก download WebChannel |
| `ui/` / `tokens.css` | หน้าจอและระบบสี Hum ที่ปรับให้อ่านภาษาไทยง่าย |
| `tools/` | executable ภายนอกและเอกสารลิขสิทธิ์ |

คิว โฟลเดอร์ และประวัติอยู่ใน `data\settings.json` พร้อม flag `folder_is_default` เพื่อใช้ Downloads ที่ Windows กำหนดและรักษาตำแหน่งที่ผู้ใช้เลือกเอง ไฟล์ชั่วคราวแยกตามงานใน `data\work` การปิดโปรแกรมหยุดงานอย่างเรียบร้อย และเปิดครั้งถัดไปโดยพักงานที่ยังไม่จบ

โปรดเก็บประกาศของเครื่องมือภายนอกและตรวจ [THIRD_PARTY.md](../THIRD_PARTY.md) เมื่อนำชุดโปรแกรมไปแจกจ่าย
