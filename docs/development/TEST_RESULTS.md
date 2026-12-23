# YT-DW 3.2.0 · Structure, architecture and optimization — 2026-10-02

- 21 unit tests passed after the source/package moves.
- Real FFmpeg/yt-dlp integration passed all video/audio formats, exact cuts,
  JPG thumbnail, Thai/English HLS language and explicit track selection.
- Real Qt checks passed HH/MM/SS, reset preservation, responsive/fixed shell,
  simultaneous queue workers, pause/reorder/cancel/retry/restore and MP4 recovery.
- Synthetic local fixtures now replace saved video requirements for queue/recovery.
- Live inline YouTube playback passed sound, seek, pause, expand, close/reopen,
  restricted-video feedback and WebChannel isolation.
- All three distributables launched with system-only PATH and bundled tools.
  Each downloaded and converted the 1–3 second MP3 segment (2.020136 s).
  Installer shortcut, per-user registration and uninstall passed; user files stayed.
- Single-file archive contains exactly one FFmpeg DLL set under tools/.
- Archify: both diagrams passed all 9 deterministic checks, showcase composition
  with 0 errors/warnings, and Chrome measurements at four viewports.
  Light/dark endpoint screenshots were inspected for readability and overlap.
- Git freshness hook passed current source and rejected a staged code change
  without a matching diagram manifest. CI uses the same dependency-free check.

## Distribution sizes (decimal MB)

| File | 3.1.1 | 3.2.0 | Reduction |
|---|---:|---:|---:|
| YT-DW-Single-x64.exe | 446.4 MB | 320.0 MB | 28.3% |
| YT-DW-Windows-x64.zip | 448.6 MB | 322.0 MB | 28.2% |
| YT-DW-Setup-x64.exe | 308.3 MB | 226.9 MB | 26.4% |

Size reductions use full shared FFmpeg, remove unused Qt debug/QML payloads
and eliminate duplicate one-file DLLs. Codecs, WebEngine and software OpenGL
remain. Hidden-player polling is skipped and queue notifications are batched at
500 ms. Fresh low CPU-count machines default to one worker; saved choices remain.
No RAM reduction or universal PC compatibility claim is based on these checks.

## Cleanup

Removed 9,617,709,058 bytes (9.62 GB) of known generated outputs. Protected user-file hashes matched before/after. The previous release, all user-data backups, tools and Inno compiler were preserved.

---

# YT-DW 3.0 friendly redesign — 2026-10-01

HH/MM/SS wheel picker and settings reset:

- Replaced the preset selects with clock fields opening three scrolling HH/MM/SS columns, exact-second selection, keyboard arrows/Home/End, a readonly summary, Apply and Cancel. No AM/PM. End supports until-clip-end, and cancel/close preserves prior values. A “ล้างค่า” button resets the current media type's format, quality, range, audio and thumbnail options while preserving type, folder and queued jobs.
- `tests/time_picker_check.py` verifies real Qt DOM scroll/click/keyboard selection, 00:01:17 serialization, until-end retention and manual override, 59-second boundary, invalid-end feedback, cancel preservation, complete reset and disabled thumbnail mode. Screenshots and modal bounds pass at 320/375/414/540/768/1180 widths including 650px height, with exactly five visible rows and one selected option per column. Existing fixed-shell/contrast/dialog checks pass. Screenshot evidence: `tests/artifacts/time-wheel-*.png`. `ui/time-picker.preview.html` displays all eight field states.

Inline YouTube player:

- Dedicated Qt WebEngine child plays directly in the main page's measured player slot; no extra window or player dialog. Official YouTube iframe controls provide play/pause, seeking, volume, captions and quality. Expand/close stay in the same application window. Remote player has no download WebChannel; the local UI's CSP and navigation restrictions are retained. App identity is included in the executable manifest and local player base URL.
- `tests/preview_player_check.py` verifies the actual user clip `983bBbJx0Mk` (Soda Pop) with a real Qt mouse click, advancing playback time, sound enabled, seek to 40s, pause, inline expand/collapse, dialog visibility, close destroying playback, reopening and an embedding-disabled message. Synthetic metadata labels initialize the test UI; video frames/playback come from the live YouTube clip. Tests verify no outer scrolling and player height >=200px at 320/375/414/540/768/1180 widths, including 540×650 and 1180×650. Evidence: `tests/artifacts/preview-playback.json`, `inline-player-*.png`.
- All 16 backend unit checks, existing Qt visual/responsive checks and full/cut MP3 UI integration pass. `Build.ps1` rebuilt the portable executable with its manifest; portable smoke connects the WebChannel, finds every tool and enables downloads. Existing portable settings match the backup SHA256; download file count is preserved. Backup: `build/user-data-20261001-171609-977`.

Single time-dropdown refinement:

- Start/end are aligned single native selects, default 00:00 / until clip end. Presets adapt to clip length (15-second increments for ordinary clips, larger intervals for long clips). An optional exact-time dialog retains second-level choice without free-text input; closing preserves the prior value.
- Qt checks verify aligned control tops, default full-clip behavior, optional picker duration suggestion, cancel/apply semantics, retained values and narrow-dialog bounds. Real UI 1–3s audio download via the exact-time choice yields 2.020136s. Default full MP3 also passes.

Automatic time defaults and non-typing controls:

- Replaced free-text time inputs with native hour/minute/second selectors. Initial 00:00:00 + “จนจบคลิป” sends empty start/end to retain full download behavior; manual values serialize as HH:MM:SS. Manual end uses analyzed duration when available. Thumbnail mode disables time controls.
- Qt visual checks verify defaults, duration suggestion, selected-value retention, responsive dialog bounds and disabled image-mode controls. Real UI integration verifies default full MP3 and a selected 1–3s MP3 cut (ffprobe 2.020136s). Video recovery regression verifies invalid ranges leave the queue paused and default full MP4 succeeds.

History UI removal requested by user:

- Removed the “ไฟล์ที่โหลดแล้ว” action, count, native history dialog, renderer/listeners and unused styles. Completed queue rows still offer file access. Existing backend history and saved downloads are retained.
- Existing Qt responsive/fixed-shell checks and real UI MP3 integration pass after adapting history-related assertions. Portable smoke exits 0; user settings SHA256 unchanged during the resource update and smoke test.

Pause/resume usability correction:

- User's saved MP4 request was queued with paused=true, no transfer logs and no error. Screenshot confirms “หยุดพักอยู่”, one waiting job and zero running jobs.
- Paused Download now opens a clear Start / Add Later choice for single links, batches and collection selections. Start resumes after a successful enqueue acknowledgement, including zero newly added jobs because of duplicate suppression. Invalid options and closing the choice leave the queue paused. Resume button has a yellow active surface.
- tests/video_recovery.py passes restored pause, close without changes, validation not resuming, duplicate not adding twice and real MP4 with video/audio. Local HTTP test and actual user YouTube clip both pass through the UI. YouTube result: H.264 1920×1080 + AAC, duration 190.589388s, 119256979 bytes. Output is isolated in tests/artifacts/video-recovery-live, not user Downloads/history.
- tests/visual_check.py includes the new dialog at 320px; existing fixed shell and contrast checks pass. tests/queue_end_to_end.py explicitly selects Add Later when testing a paused queue.

- Real Qt visual_check.py passes responsive widths 320/375/414/768/1180, text/focus/boundary contrast, local font loading, and fixed main-window geometry at 540×650 through 1536×864. Main type is 18px and primary action 22px.
- Filled clip preview, active advanced options, running queue and error notices fit short windows, including 1180×780 and 1280×800. Settings, collection, history, logs, queue management and commands pass narrow-dialog checks at 320px.
- MP3 is the initial format. Switching modes changes the main action and format choices; advanced values persist after closing. Queue management dialog retains concurrency, bulk retry/clear/stop features.
- end_to_end.py passes actual UI analysis → real MP3 download → saved history → success. queue_end_to_end.py passes real simultaneous downloads, pause/reorder/cancel/retry, collection selection, persisted recovery, stop/clear and graceful close.
- Updated portable HTML/CSS/JS/tokens in place. YT-DW.exe --smoke-test exits 0 with connected=true, ready=true and all tools available. SHA256 comparisons preserve all four existing files under portable data and Downloads.
- Evidence: tests/artifacts/ui-fixed-*.png, ui-friendly-active-*.png and v3-portable-ready.json/png. Visual state fixtures are synthetic; integration downloads use real yt-dlp and FFmpeg with local HTTP sources. Baseline format/YouTube checks below were not repeated for this visual-only change.

---

# YT-DW 2.1 fixed-window layout — 2026-10-01

- Main application uses a fixed-height shell with no page scrollbar. Actions remain inside their panel, including at the real minimum 540×650.
- Layout assertions passed at 540×650, 768×650, 960×650, 1180×650, 1180×820, 1280×720, 1536×864 and 320×900. Both input and queue panels have no clipped actions or panel overflow, root scroll height matches viewport height, and footer is visible.
- Narrow windows use keyboard-accessible Add/Queue tabs. Successful enqueue switches to the queue at narrow widths.
- Advanced settings, job details and history are native dialogs. Closing advanced settings retains values; active option count is visible. Long lists and logs scroll within their own regions.
- Existing responsive and contrast checks still pass. Evidence: tests/visual_check.py and tests/artifacts/ui-fixed-*.png.

---

# YT-DW 2.0 verification — 2026-10-01

All selected features implemented and checked with the bundled yt-dlp/FFmpeg/Deno.

- 16 unit tests: URL validation, mode/height filters, cancellation, timestamps, audio metadata, canonical duplicate handling, concurrency slots, pending reorder, paused recovery, channel normalization and nested collection entries.
- tests/integration.py: real local HTTP MP4/MP3 downloads, Unicode paths, progress, ffprobe streams and repeated no-overwrite preservation.
- tests/advanced_integration.py: real MKV/WebM/M4A/AAC/WAV/FLAC/Opus/OGG/ALAC conversions, ffprobe codec/container checks; 0.5–1.5s cut with duration tolerance; JPG only and video+JPG; HLS English/Thai discovery and explicit track selection. Decoded Thai output has the expected 880Hz tone rather than the English track's 440Hz.
- tests/queue_end_to_end.py: QWebChannel → real Qt workers → real yt-dlp processes; two concurrent jobs, pause preserving running workers, reorder, cancel/retry, history; real HTML5 collection enumeration and selection; stop-all/clear; graceful close while two downloads run restores all unfinished jobs queued and paused.
- tests/end_to_end.py: actual UI analysis → MP3 queued download → persisted history, unlocked add action and visible CTA at 1280×800.
- tests/visual_check.py: real Qt rendering at 320/375/414/768/1180 CSS px, no horizontal overflow, local Thai fonts, token contrast, palette, input validation, audio/video/thumbnail toggles, utility cancellation and queue progress. State screenshots from visual_check are synthetic.
- Live YouTube: public Google for Developers upload playlist and channel each enumerated 3 entries successfully; tests/artifacts/playlist-live.json and channel-live.json.
- Live YouTube cut: jNQXAC9IVRw, 360p ceiling, seconds 1–3, JPG thumbnail. ffprobe measured 2.0s; tests/artifacts/youtube-v2-result.json and youtube-v2/.
- Portable: Build.ps1 completed; YT-DW.exe --smoke-test exited 0, QWebChannel connected, controls ready and all tools found. tests/artifacts/v2-portable-ready.json and .png.
- Existing portable data/settings.json and existing downloaded MP4 were backed up before rebuilding and restored. SHA256 comparisons matched. Backup remains under build/user-data-20261001-*.

Limits: authentication/cookies are not added; unavailable/private/live content can fail. Collection reader displays the selected first 50–500 entries, not an unlimited full-channel scan. Formats/tracks depend on what the source exposes. WebM and exact cuts may re-encode. Individual transfer percentages refer to the current media component; aggregate percentage counts finished jobs including failed/cancelled jobs, with success count shown separately. Offscreen Qt test runs can emit GPU fallback diagnostics despite successful software-rendered captures.

---

Previous v1 evidence (historical):

# Validation — 2026-10-01

- 9 unit checks passed: URL/scheme validation, literal query handling, height cap on both video format branches, audio conversion options, metadata handling, machine events, Unicode paths and cancellation before/during a process.
- Real yt-dlp/FFmpeg integration passed: direct HTTP video metadata, MP4 and MP3 outputs, audio/video streams checked with ffprobe, Thai directory names, progress events and preservation of existing files.
- Public YouTube sample `jNQXAC9IVRw` metadata and MP4 download passed. ffprobe verified H.264 video, AAC audio and approximately 19 seconds of content. This checks one public clip, not every site or access condition.
- Qt frontend checks passed at 320/375/414/768/1180 widths, plus URL validation, command palette, format switching, work states and WCAG token contrast.
- Full UI action flow passed: QWebChannel → background worker → yt-dlp → FFmpeg MP3 → final path → persisted history → success state → controls unlocked.
- Packaging uses a scoped PATH to prevent unrelated native dependencies being picked up during PyInstaller DLL discovery.
- Final windowed portable executable smoke test passed with exit code 0, HTML resources loaded, QWebChannel connected, download controls ready and all four tools detected.

Commands are recorded in README.md. Diagnostic screenshots and local test outputs are under tests/artifacts. Production download history was not filled with test files.
# YT-DW 3.1 Windows distributables — 2026-10-01

- `Build-Release.ps1` produced single EXE, portable ZIP and Thai/English Inno Setup installer with version metadata 3.1.0 and SHA256 checksums.
- `packaging/verify_release.py` opened all three distributions from fresh Thai/space-containing folders, with PATH limited to Windows directories. Each loaded the UI, connected WebChannel, enabled download controls and ran all four bundled tools successfully.
- Each packaged app downloaded a local HTTP MP4 fixture and converted its 1–3 second segment to MP3. ffprobe verified MP3 audio and 2.020136 seconds. This is a reproducible packaging check, not a guarantee that every remote site or restricted video works.
- Single EXE contained UI/player/fonts/tools/notices, excluded user data, used a separate persistent data root and cleaned up its temporary extraction directory after exit.
- Installer created a Start Menu shortcut and per-user uninstall entry, launched successfully, then uninstalled while preserving the downloaded MP3 and settings bytes.
- 17 unit tests passed, including bundled-tool discovery and persistent yt-dlp updates. Time wheel/reset checks, actual UI MP3 download, and live inline YouTube playback checks passed.
- Five pre-existing portable user files were restored unchanged from the build backup. Release packages exclude local queue/settings/downloads.
- Evidence: `build/release-verification.log`, `build/release-verify-daaf6614/result.json` and per-form JSON/screenshots in that directory. Build/test artifacts are excluded from Git.
# YT-DW 3.1.1 Windows Downloads default — 2026-10-01

- Default output uses QStandardPaths.DownloadLocation. Fresh installs and legacy app-folder defaults use Windows Downloads; explicit user selections remain saved. Pending jobs retain their original output folders.
- 21 unit tests passed, including relocated Downloads, legacy migration, explicit folder persistence through Bridge save/reload and unchanged pending-job destinations.
- Source UI MP3 download/cut passed. All three frozen distributions reported the OS Downloads location, loaded successfully with a clean Windows PATH and converted a 1–3 second MP3 segment (2.020136 seconds).
- Installer shortcut/registry and uninstall preservation checks passed. Five existing portable user files remained byte-identical. Evidence: `build/downloads-release-check.log`, `build/release-verify-422b4bf9/` and `build/downloads-ui-test.log`.

# YT-DW 3.2.1 · โลโก้เดสก์ท็อปและ Portable ZIP

- Unit tests ผ่าน 37 รายการ รวมการกู้คืนคิวและ Downloads ของ Windows ตรวจหน้าจอ Qt จริงที่ความกว้าง 320–1536 px และถ่ายภาพหน้าหลักกับเครื่องเล่นใหม่
- ตรวจการเล่น YouTube จริง การเลื่อนเวลา หยุด ขยาย และเปิดใหม่ หน้าเครื่องเล่นใช้โปรไฟล์แยกและไม่มี WebChannel ที่เรียก backend ได้ตามการตรวจจากโค้ดและเทสต์
- เทสต์คิวผ่าน Qt และเครื่องมือจริง ครอบคลุมดาวน์โหลดพร้อมกัน พัก จัดลำดับ ยกเลิก ลองใหม่ อ่านรายการคลิป และกู้คืนงานหลังปิดแอป
- ตรวจ PE เป็น Windows x64 และเปรียบเทียบไอคอนฝังใน EXE ครบ 10 ขนาดตั้งแต่ 16 ถึง 256 px กับ `app.ico` ส่วน SVG ที่บันเดิลตรงกับต้นฉบับ
- Portable ZIP ผ่าน CRC และ SHA-256 ตรวจรายชื่อไฟล์ใน ZIP แล้วไม่พบโฟลเดอร์ข้อมูลผู้ใช้ แตก ZIP ในโฟลเดอร์ใหม่และเปิดด้วย PATH ที่มีเฉพาะ Windows เครื่องมือในชุดรันได้และตัด MP3 จากไฟล์ตัวอย่างในเครื่องสำเร็จ
- เปิดแผนภาพระบบและลำดับดาวน์โหลดใน Chrome ผ่าน Archify ทั้งสองแผนภาพผ่านการวัดขนาดเดสก์ท็อปและตรวจภาพธีมสว่างกับธีมมืด
- การตรวจรอบนี้ครอบคลุมตัวแอป Windows x64 และ Portable ZIP งานตรวจ dependency advisories และ code signing อยู่ในแผนตาม `SECURITY.md`
