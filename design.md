# YT-DW design system

Hallmark redesign · 2026-10-01 · Thai consumer desktop utility.

Audience: ordinary Windows users, including older listeners. Prioritize reading and a clear next action. Main flow: paste a link → choose song, video or cover → download. Song/MP3 is the initial choice. Preserve yt-dlp, the queue, advanced options and saved user files.

Genre: playful, restrained. Macrostructure: Guided Workbench. Navigation: N1 wordmark/menu. Footer: Ft5 utility statement. Enrichment: none; icons explain actions and clip previews use real metadata.

Theme: Hum adapted for Thai readability. Warm cream background, yellow primary action with dark text, soft cyan queue panel, dark blue secondary actions, dark red errors and dark green success. All colors must reference tokens.css. Yellow is a button surface, never low-contrast text. Selected modes use a dark border and checkmark as well as color.

Typography: locally bundled Noto Sans Thai for body and headings; Space Grotesk display fallback; JetBrains Mono for diagnostic logs. Main text 18px, supporting text at least 16px, section headings 22px, primary action 22px. Upright headings. No reduction of readable text to fit the window.

Controls: minimum 44px interactive targets, primary actions at least 56px. Visible labels, native radio/select/dialog behavior, 3px keyboard focus ring, constant border widths across states. Primary press feedback uses a small vertical shift. Respect reduced motion.

Layout: fixed viewport shell with no main page scrolling. Two panels from 1088 CSS px; below that, switch between Download and List tabs. At short heights, simplify nonessential supporting copy and spacing. Only URL text, queue rows, long collections, advanced dialog content and logs scroll within their regions. The native minimum window is 540×650; verify 320/375/414/768px web renders too.

Keep detailed format, resolution, time, language and thumbnail controls in Settings. Keep concurrency, bulk retry, clearing finished rows and stopping unfinished rows in Manage List. Give the folder a short readable name with the full path in its tooltip. Completed queue rows reveal their saved files. A separate download-history view is omitted by user request.

Time selection uses one native dropdown per boundary, aligned on the same row. Default start is 00:00 and end is “จนจบคลิป”. Presets display MM:SS or HH:MM:SS and adapt their interval to the analyzed duration. “เลือกเวลาเอง…” opens an optional hour/minute/second picker for exact seconds without typing; closing it leaves the existing choice intact. Default requests retain the full-clip path without unnecessary cutting. Invalid end-before-start settings have a visible error; thumbnail mode disables time selection.

Copy: concise Thai verbs; prefer “รายการ”, “หยุดพัก”, “ดาวน์โหลดต่อ”. Never invent download statistics or clip metadata. Main action must disclose paused behavior. File/quality choices and other advanced options stay selected after closing their dialog.

YouTube preview plays inline on the main page, with no separate player window. A dedicated WebEngine child occupies the measured player slot and has no download WebChannel. While watching, hide the link editor and compact mode cards to retain a player of at least 200px height plus visible download/settings controls at 540×650. Close restores the link editor; expand uses the same window. Pause/hide the player during dialogs or when switching away from the Download tab. All local controls use the locked typography and color tokens.

Validation: actual Qt screenshots, text/focus/boundary contrast, keyboard/native dialogs, uncut actions at minimum height, busy/error/success states, real MP3 download and queue/collection integration.
