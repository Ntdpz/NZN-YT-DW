# YT-DW design system

Hallmark redesign · 2026-10-01 · Thai consumer desktop utility.

Audience: ordinary Windows users, including older listeners. Prioritize reading and a clear next action. Main flow: paste a link → choose song, video or cover → download. Song/MP3 is the initial choice. Preserve yt-dlp, the queue, advanced options and saved user files.

The main surface shows a numbered rail, one step at a time, and a persistent download result panel. The header has the app name and one Options button. Options contains preview, playlist/channel, download settings, destination selection and update actions. Clip previews continue to show real metadata.

The light theme uses a forest-green masthead, warm neutral work area, and pale green results column. The dark theme uses deep green surfaces. The mint SVG also generates the Windows ICO. Red and green status colors supplement readable text.

Typography: locally bundled Noto Sans Thai for body and headings; Space Grotesk display fallback; JetBrains Mono for diagnostic logs. Main text 18px, supporting text at least 16px, section headings 22px, primary action 22px. Upright headings. No reduction of readable text to fit the window.

Controls: minimum 44px interactive targets, primary actions at least 56px. Visible labels, native radio/select/dialog behavior, 3px keyboard focus ring, constant border widths across states. Primary press feedback uses a small vertical shift. Respect reduced motion.

Layout: fixed viewport shell with no main page scrolling. Three columns show from 1088 CSS px. On narrower windows the step rail moves above the form and the user selects the Download or Results tab. At short heights, simplify nonessential supporting copy and spacing. Only URL text, queue rows, long collections, advanced dialog content and logs scroll within their regions. The native minimum window is 540×650; verify 320/375/414/768px web renders too.

Keep detailed format, resolution, time, language and thumbnail controls in Settings, reached from Options. Keep pause/resume, filtering, logs, concurrency and bulk actions in Manage List. The results panel shows per-file progress and has shortcuts to the destination and Manage List. Give the folder a short readable name with the full path in its tooltip. Completed queue rows reveal their saved files. A separate download-history view is omitted by user request.

Time selection uses aligned clock buttons per boundary, opening a three-column HH/MM/SS wheel with five visible rows and no AM/PM. Scroll, click or keyboard arrows select exact seconds; the highlighted center row and readonly summary disclose the draft. Apply commits it; Cancel/Close retains the previous selection. Default start is 00:00:00 and end is “จนจบคลิป”; the end picker has an until-end checkbox. Default requests retain the full-clip path without unnecessary cutting. Invalid end-before-start settings have a visible error; thumbnail mode disables time selection. Settings header includes “ล้างค่า” to restore default format for the chosen media type, best quality, full range, automatic audio and no extra thumbnail, preserving media type, folder and queued requests. A live success message confirms the reset.

Copy: concise Thai verbs; prefer “รายการ”, “หยุดพัก”, “ดาวน์โหลดต่อ”. Never invent download statistics or clip metadata. Main action must disclose paused behavior. File/quality choices and other advanced options stay selected after closing their dialog.

YouTube preview plays inline on the main page, with no separate player window. A dedicated WebEngine child occupies the measured player slot and has no download WebChannel. While watching, hide the link editor and retain a player of at least 200px at 540×650. The fixed footer remains usable and changing steps hides and pauses the player. Close restores the link editor; expand uses the same window. Pause/hide the player during dialogs or when switching away from the Download tab. All local controls use the locked typography and color tokens.

Validation: actual Qt screenshots, text/focus/boundary contrast, keyboard/native dialogs, uncut actions at minimum height, busy/error/success states, real MP3 download and queue/collection integration.

## ขั้นตอนดาวน์โหลดสำหรับผู้สูงอายุ

- จัดหน้าดาวน์โหลดเป็นขั้นตอนที่มีหมายเลขต่อเนื่อง (Step 1, 2, 3 …) เช่น 1 วางลิงก์ → 2 เลือกประเภทไฟล์ → 3 ดาวน์โหลด ให้เห็นชัดว่าตอนนี้อยู่ขั้นไหนและต้องกดอะไรต่อ
- เน้นปุ่มวางลิงก์เมื่อช่องว่าง ใช้เครื่องหมายเลือกในขั้น 2 และปุ่มดาวน์โหลดขนาดใหญ่ในขั้น 3 ใช้คำกริยาภาษาไทยที่บอกผลของการกด และเก็บตัวเลือกที่ใช้นาน ๆ ครั้งไว้ในเมนูตั้งค่า ลดจำนวนปุ่มที่ต้องตัดสินใจในหน้าหลัก
- วางผลลัพธ์และรายการดาวน์โหลดด้านขวาบนหน้าจอแบบสองคอลัมน์ แต่ละรายการที่กำลังดาวน์โหลดแสดงแถบความคืบหน้า พร้อมเปอร์เซ็นต์เมื่อได้รับค่ามากกว่า 0 ใช้ลายเฉียงคงที่ระหว่างรอข้อมูล กำลังแปลง หรือกำลังหยุด หน้าต่างแคบใช้แท็บผลดาวน์โหลด
- หน้าต่างแคบคงแท็บเดิมเมื่อเพิ่มรายการและแสดงข้อความยืนยันใต้ขั้นตอนปัจจุบัน รักษาตำแหน่งปุ่มและส่วนต่าง ๆ ให้คงที่ระหว่างเปลี่ยนขั้นหรืออัปเดตสถานะ หลีกเลี่ยงการกะพริบ แอนิเมชันที่ไม่จำเป็น และการย้ายหรือซ่อนปุ่มกะทันหัน

การตรวจรอบนี้ครอบคลุม Qt ธีมสว่างและมืด การปฏิเสธ URL `file:` ใน UI การแยก WebChannel ของเครื่องเล่น YouTube การปิดปลั๊กอินในโปรดักชัน และการบล็อก redirect ไปยัง loopback ตามชุดทดสอบความปลอดภัย ส่วนการทดสอบสิทธิ์ของหน้า remote เพิ่มเติมยังอยู่ในแผนของ [SECURITY.md](../../SECURITY.md)

แอปแปลงไฟล์ในเครื่อง การดาวน์โหลดต้องเข้าถึงต้นทางหรือ CDN และเครื่องเล่นในแอปต้องเข้าถึง YouTube
