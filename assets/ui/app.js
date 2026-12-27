"use strict";
const $ = id => document.getElementById(id);
let backend = null, available = false, busy = false, logLines = [], action = "";
let metadataUrl = "", metadataTitle = "", selectedJob = "", collectionSource = "", collectionEntries = [];
let pausedEntries = null, resumeAfterEnqueue = false;
let metadataDuration = 0;
let previewTimer, pendingPreview = "";
let queue = { jobs: [], paused: false, concurrency: 2 };
const activeStates = ["running", "processing", "cancelling"];
const stateNames = { queued: "รอคิว", running: "กำลังโหลด", processing: "กำลังแปลง", cancelling: "กำลังหยุด", success: "เสร็จแล้ว", error: "ไม่สำเร็จ", cancelled: "ยกเลิกแล้ว" };
const labels = { analyze: "กำลังอ่านข้อมูลคลิป", collection: "กำลังอ่านรายการคลิป" };
const formats = { video: ["mp4", "mkv", "webm"], audio: ["mp3", "m4a", "aac", "wav", "flac", "opus", "vorbis", "alac"], thumbnail: ["thumbnail"] };
function setText(id, value) { $(id).textContent = value; }
function renderFolder(path) {
  $("folder").title = path;
  setText("folder", path.replace(/[\\/]+$/, "").split(/[\\/]/).pop() || path);
}
function downloadLabel() {
  const format = kind() === "thumbnail" ? "ภาพปก" : $("file-format").value.toUpperCase();
  setText("download-label", queue.paused || queue.jobs.some(job => activeStates.includes(job.state) || job.state === "queued")
    ? `เพิ่ม ${format} เข้าคิว` : `ดาวน์โหลด ${format}`);
}
function element(tag, cls, text) { const node = document.createElement(tag); if (cls) node.className = cls; if (text !== undefined) node.textContent = text; return node; }
function notice(text, state = "error") { setText("notice", text); $("notice").hidden = !text; $("notice").dataset.state = state; }
function log(value) { if (!value) return; logLines.push(String(value)); logLines = logLines.slice(-100); setText("log", logLines.join("\n")); }
function badge(text, state = "") { setText("state-badge", text); $("state-badge").dataset.state = state; }
function duration(value) { const s = Math.round(Number(value) || 0); return s >= 3600 ? `${Math.floor(s / 3600)}:${String(Math.floor(s % 3600 / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}` : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; }
function bytes(value) { const n = Number(value); return !Number.isFinite(n) || n <= 0 ? "—" : n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB/s` : `${(n / 1024).toFixed(0)} KB/s`; }
function lock(value) {
  busy = value;
  for (const id of ["analyze", "browse", "collection-read"]) $(id).disabled = value || !available;
  $("download").disabled = !available;
  $("choose-folder").disabled = !available;
  $("cancel").hidden = !value; $("cancel").disabled = false;
  selectionChanged();
}
function urls(single = false) {
  const values = $("url").value.trim().split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  const valid = values.length > 0 && values.length <= 500 && values.every(value => {
    try { const u = new URL(value); return ["http:", "https:"].includes(u.protocol) && u.hostname && !u.username && !u.password && !/\s/.test(value); } catch (_) { return false; }
  });
  const okay = valid && (!single || values.length === 1);
  $("url").setAttribute("aria-invalid", okay ? "false" : "true");
  $("url-help").classList.toggle("error", !okay);
  setText("url-help", okay ? `${values.length} ลิงก์ · บรรทัดละหนึ่งลิงก์` : single && values.length > 1 ? "ดูชื่อคลิปหรือเพลย์ลิสต์ครั้งละหนึ่งลิงก์" : !values.length ? "ยังไม่มีลิงก์ · คัดลอกลิงก์แล้วกดวาง" : values.length > 500 ? "เพิ่มได้ครั้งละไม่เกิน 500 ลิงก์" : "ลิงก์ไม่ถูกต้อง · คัดลอกลิงก์จากหน้าคลิปอีกครั้ง");
  return okay ? values : null;
}
function kind() { return document.querySelector('[name="mode"]:checked').value; }
const timeSelections = { start: 0, end: null };
const draftTime = { hours: 0, minutes: 0, seconds: 0 };
const wheelLimits = { hours: 168, minutes: 60, seconds: 60 };
let editingTime = "start";
function timeSeconds(prefix) { return timeSelections[prefix] || 0; }
function prettyTime(seconds) {
  const value = Number(seconds) || 0;
  return [Math.floor(value / 3600), Math.floor(value % 3600 / 60), value % 60].map(v => String(v).padStart(2, "0")).join(":");
}
function renderTimeChoices() {
  for (const prefix of ["start", "end"]) {
    setText(`range-${prefix}-value`, timeSelections[prefix] === null ? "จนจบคลิป" : timeValue(prefix));
  }
}
function setTime(prefix, seconds) {
  timeSelections[prefix] = prefix === "end" && seconds === null ? null : Math.min(604799, Math.max(0, Math.floor(Number(seconds) || 0)));
  renderTimeChoices();
}
function timeValue(prefix) {
  const value = timeSeconds(prefix);
  return [Math.floor(value / 3600), Math.floor(value % 3600 / 60), value % 60].map(v => String(v).padStart(2, "0")).join(":");
}
function rangeStatus() {
  const disabled = kind() === "thumbnail";
  $("range-start").disabled = disabled; $("range-end").disabled = disabled;
  const invalid = !disabled && timeSelections.end !== null && timeSeconds("end") <= timeSeconds("start");
  $("range-end").setAttribute("aria-invalid", String(invalid));
  $("range-start").dataset.state = timeSeconds("start") ? "success" : "";
  $("range-end").dataset.state = invalid ? "error" : timeSelections.end !== null ? "success" : "";
  $("range-help").classList.toggle("error", invalid);
  setText("range-help", disabled ? "ภาพปกไม่ใช้ช่วงเวลา" : invalid ? "เวลาสิ้นสุดต้องมากกว่าเวลาเริ่มต้น" : !timeSeconds("start") && timeSelections.end === null ? "โหลดเต็มคลิปอัตโนมัติ ตั้งแต่ 00:00:00 จนจบ" : `โหลดตั้งแต่ ${prettyTime(timeSeconds("start"))} ${timeSelections.end === null ? "จนจบคลิป" : "ถึง " + prettyTime(timeSeconds("end"))}`);
}
function openTimePicker(prefix) {
  if ($(`range-${prefix}`).disabled) return;
  $(`range-${prefix}`).setAttribute("aria-busy", "true");
  $(`range-${prefix}`).setAttribute("aria-expanded", "true");
  editingTime = prefix;
  const value = Math.min(604799, timeSelections[prefix] ?? (metadataDuration > timeSeconds("start") ? Math.floor(metadataDuration) : timeSeconds("start") + 60));
  $("time-until-label").hidden = prefix !== "end";
  $("time-until-end").checked = prefix === "end" && timeSelections.end === null;
  setText("time-heading", prefix === "start" ? "เลือกเวลาเริ่ม" : "เลือกเวลาสิ้นสุด");
  $("time-dialog").showModal();
  setWheelValue("hours", Math.floor(value / 3600));
  setWheelValue("minutes", Math.floor(value % 3600 / 60));
  setWheelValue("seconds", value % 60);
  $("time-hours").focus({preventScroll:true});
  requestAnimationFrame(() => $(`range-${prefix}`).setAttribute("aria-busy", "false"));
}
function updateTimePreview() {
  setText("time-preview", editingTime === "end" && $("time-until-end").checked ? "จนจบคลิป" : Object.values(draftTime).map(n => String(n).padStart(2,"0")).join(":"));
}
function wheelRowHeight(unit) { return $(`time-${unit}`).firstElementChild.getBoundingClientRect().height || 44; }
function setWheelValue(unit, value, user = false, align = true) {
  const selected = Math.max(0, Math.min(wheelLimits[unit] - 1, Math.round(Number(value) || 0)));
  draftTime[unit] = selected;
  const wheel = $(`time-${unit}`);
  wheel.dataset.value = String(selected);
  wheel.setAttribute("aria-activedescendant", `wheel-${unit}-${selected}`);
  for (const option of wheel.children) option.setAttribute("aria-selected", String(Number(option.dataset.value) === selected));
  if (align) wheel.scrollTop = selected * wheelRowHeight(unit);
  if (user) $("time-until-end").checked = false;
  updateTimePreview();
}
function resetAdvanced() {
  $("file-format").value = formats[kind()][0];
  $("quality").value = "best";
  $("audio-track").value = "";
  $("save-thumbnail").checked = false;
  $("embed-cover").checked = false;
  setTime("start", 0); setTime("end", null);
  rangeStatus(); qualityHelp(); advancedStatus(); downloadLabel();
  setText("advanced-feedback", "คืนค่าเริ่มต้นแล้ว"); $("advanced-feedback").hidden = false;
}
function formatChanged() {
  const type = kind();
  const previous = $("file-format").value;
  $("file-format").replaceChildren(...formats[type].map(value => {
    const option = element("option", "", value === "vorbis" ? "OGG · Vorbis" : value === "thumbnail" ? "JPG · ภาพปก" : value.toUpperCase()); option.value = value; return option;
  }));
  if (formats[type].includes(previous)) $("file-format").value = previous;
  $("file-format").disabled = type === "thumbnail";
  $("quality").disabled = type !== "video";
  for (const id of ["audio-track", "save-thumbnail"]) $(id).disabled = type === "thumbnail";
  embedStatus();
  rangeStatus();
  qualityHelp();
  advancedStatus();
  downloadLabel();
}
function canEmbed() { return kind() === "audio" && $("file-format").value !== "wav"; }
function embedStatus() {
  const allowed = canEmbed();
  $("embed-cover").disabled = !allowed;
  if (!allowed) $("embed-cover").checked = false;
  setText("embed-help", kind() !== "audio" ? "ใช้ได้เมื่อเลือกโหลดเพลง" : !allowed ? "WAV ฝังภาพปกไม่ได้ เลือก MP3, M4A, FLAC หรือ OPUS แทน" : $("embed-cover").checked && $("save-thumbnail").checked ? "ภาพปกที่บันทึกแยกจะเป็น PNG จัตุรัสเดียวกับที่ฝังในไฟล์" : "ใส่ภาพปกจัตุรัส ชื่อเพลง ศิลปิน อัลบั้มและปีที่ออก (ถ้ามี) · ชื่อไฟล์เป็น ศิลปิน - ชื่อเพลง · ลิงก์จาก music.youtube.com ได้ข้อมูลครบที่สุด");
}
function qualityHelp() {
  const card = document.querySelector(`[name="mode"][value="${kind()}"]`).closest("label");
  card.querySelector("small").textContent = $("file-format").selectedOptions[0].textContent;
  setText("quality-help", kind() === "thumbnail" ? "บันทึกเฉพาะภาพปก JPG โดยไม่โหลดวิดีโอ" : kind() === "audio" ? "แยกเสียงจากต้นทางแล้วแปลงเป็นรูปแบบที่เลือก" : $("file-format").value === "webm" ? "แปลงเป็น WebM เมื่อจำเป็น อาจใช้เวลาเพิ่ม" : "ใช้ความละเอียดที่มีจากคลิป โดยไม่เกินค่าที่เลือก");
}
function options() {
  const selected = kind() === "thumbnail" ? "" : $("audio-track").value;
  return { mode: $("file-format").value, quality: kind() === "video" ? $("quality").value : "best",
    start: kind() === "thumbnail" || !timeSeconds("start") ? "" : timeValue("start"), end: kind() === "thumbnail" || timeSelections.end === null ? "" : timeValue("end"),
    thumbnail: kind() !== "thumbnail" && $("save-thumbnail").checked, embed: canEmbed() && $("embed-cover").checked,
    language: selected.startsWith("lang:") ? selected.slice(5) : "", track: selected.startsWith("track:") ? selected.slice(6) : "" };
}
function addJobs(entries, resume = false) {
  if (!backend) return false;
  const settings = options();
  if (settings.track && (entries.length !== 1 || entries[0].url !== metadataUrl)) {
    notice("แทร็กเฉพาะใช้กับคลิปที่อ่านข้อมูลเท่านั้น สำหรับหลายคลิปให้เลือกภาษา หรือเสียงอัตโนมัติ"); return false;
  }
  resumeAfterEnqueue = resume;
  notice(""); backend.enqueue(JSON.stringify({ ...settings, entries }));
  return true;
}
function requestDownload(entries) {
  if (!queue.paused) { addJobs(entries); return; }
  pausedEntries = entries;
  const pending = queue.jobs.filter(j => j.state === "queued").length;
  setText("paused-download-help", pending ? `กดเริ่มดาวน์โหลดเพื่อโหลดคลิปที่เลือกและรายการที่รอ ${pending} รายการ หรือเพิ่มไว้ก่อนเพื่อให้คิวยังหยุดพัก` : "กดเริ่มดาวน์โหลดเพื่อโหลดคลิปที่เลือก หรือเพิ่มไว้ก่อนเพื่อให้คิวยังหยุดพัก");
  $("paused-download").showModal();
  $("paused-download-start").focus();
}
function start(next) {
  if (!backend) return;
  if (next === "download") { const values = urls(); if (values) requestDownload(values.map(url => ({ url, title: url === metadataUrl && metadataTitle ? metadataTitle : url }))); else $("url").focus(); return; }
  if (busy) return;
  const values = urls(true);
  if (!values) { $("url").focus(); return; }
  clearTimeout(previewTimer); previewTimer = undefined;
  pendingPreview = "";
  notice(""); backend.start(JSON.stringify({ action: next, url: values[0] }));
}
function tryAutoPreview() {
  if (!available || busy || !pendingPreview || pendingPreview !== $("url").value.trim()) return;
  start("analyze");
}
function sourceChanged() {
  clearTimeout(previewTimer); previewTimer = undefined;
  pendingPreview = "";
  const value = $("url").value.trim();
  if ($("url").getAttribute("aria-invalid") === "true") urls();
  if (metadataUrl && metadataUrl === value) return;
  if (document.body.dataset.player) backend?.stopPreview();
  metadataUrl = ""; metadataTitle = ""; metadataDuration = 0;
  renderTimeChoices(); rangeStatus();
  setText("video-title", "คลิปของคุณจะแสดงที่นี่");
  setText("video-meta", "");
  const image = $("thumbnail");
  image.onload = image.onerror = null;
  image.hidden = true; image.removeAttribute("src");
  $("thumbnail-placeholder").hidden = false;
  $("play-preview").hidden = true;
  if ($("audio-track").value.startsWith("track:")) $("audio-track").value = "";
  if (value.length > 8192 || !youtubeClip(value)) return;
  pendingPreview = value;
  previewTimer = setTimeout(() => {
    previewTimer = undefined;
    tryAutoPreview();
  }, 350);
}
function renderMetadata(info) {
  metadataTitle = info.title;
  $("play-preview").hidden = !youtubeClip(metadataUrl);
  metadataDuration = Number(info.duration) || 0;
  renderTimeChoices(); rangeStatus();
  setText("video-title", info.title); setText("video-meta", [info.author, info.duration ? duration(info.duration) : "", info.source].filter(Boolean).join(" · "));
  const image = $("thumbnail"); image.hidden = true; $("thumbnail-placeholder").hidden = false;
  image.onload = () => { image.hidden = false; $("thumbnail-placeholder").hidden = true; };
  image.onerror = () => { image.hidden = true; $("thumbnail-placeholder").hidden = false; };
  if (info.thumbnail?.startsWith("https://")) image.src = info.thumbnail; else image.removeAttribute("src");
  const defaults = [["", "เสียงต้นฉบับ / อัตโนมัติ"], ["lang:th", "ภาษาไทย · th"], ["lang:en", "ภาษาอังกฤษ · en"], ["lang:ja", "ภาษาญี่ปุ่น · ja"], ["lang:ko", "ภาษาเกาหลี · ko"], ["lang:zh", "ภาษาจีน · zh"]];
  for (const language of info.languages || []) if (!defaults.some(([v]) => v === "lang:" + language)) defaults.push(["lang:" + language, language]);
  const select = $("audio-track"), previous = select.value;
  select.replaceChildren(...defaults.map(([value, label]) => { const opt = element("option", "", label + (value && (info.languages || []).includes(value.slice(5)) ? " · มีในคลิปนี้" : "")); opt.value = value; return opt; }));
  if ((info.tracks || []).length) {
    const group = element("optgroup"); group.label = "แทร็กเฉพาะคลิปนี้";
    for (const track of info.tracks) { const opt = element("option", "", [track.id, track.language, track.note, track.ext, track.abr ? Math.round(track.abr) + " kbps" : ""].filter(Boolean).join(" · ")); opt.value = "track:" + track.id; group.append(opt); }
    select.append(group);
  }
  if ([...select.options].some(o => o.value === previous)) select.value = previous;
  setText("track-help", (info.languages || []).length ? `ภาษาที่พบ: ${info.languages.join(", ")} · แทร็กเฉพาะใช้กับคลิปนี้เท่านั้น` : "ต้นทางไม่ได้ระบุภาษาเสียง · ใช้เสียงอัตโนมัติ หรือเลือกแทร็กเฉพาะคลิปนี้");
}
function youtubeClip(value) {
  try {
    const url = new URL(value), host = url.hostname.toLowerCase();
    if (!/^https?:\/\//i.test(value) || url.username || url.password || /[\s\\]/.test(value)) return false;
    let id = "";
    if (host === "youtu.be") id = url.pathname.replace(/^\/+|\/+$/g, "");
    else if (host === "youtube.com" || host.endsWith(".youtube.com")) id = url.searchParams.get("v") || (/^\/(shorts|embed|live)\//.test(url.pathname) ? url.pathname.split("/")[2] : "");
    return /^[A-Za-z0-9_-]{11}$/.test(id);
  } catch (_) { return false; }
}
$("play-preview").addEventListener("click", () => {
  if (backend && !document.body.dataset.player && metadataUrl === $("url").value.trim() && youtubeClip(metadataUrl)) backend.playPreview(JSON.stringify({url: metadataUrl, title: metadataTitle}));
});
let playerLayoutPending = false;
function syncPlayerLayout() {
  if (!backend || playerLayoutPending) return;
  playerLayoutPending = true;
  requestAnimationFrame(() => {
    playerLayoutPending = false;
    const slot = $("player-slot"), rect = slot.getBoundingClientRect();
    const expanded = document.body.dataset.expanded === "true";
    const top = expanded ? 0 : document.querySelector("main").getBoundingClientRect().top;
    const visible = Boolean(document.body.dataset.player) && rect.height >= 200 && rect.top >= top - 1 && rect.bottom <= innerHeight + 1 && !document.querySelector("dialog[open]") && !document.hidden;
    backend.previewLayout(JSON.stringify({visible, x:rect.x, y:rect.y, width:rect.width, height:rect.height, viewport:innerWidth}));
  });
}
function playerExpanded(enabled) {
  document.body.dataset.expanded = String(enabled);
  setText("player-expand", enabled ? "ย่อ" : "ขยาย");
  syncPlayerLayout();
}
$("player-close").addEventListener("click", () => backend?.stopPreview());
$("player-expand").addEventListener("click", () => { if (document.body.dataset.expanded === "true") backend?.exitPreviewFullscreen(); playerExpanded(document.body.dataset.expanded !== "true"); });
document.addEventListener("keydown", event => { if (event.key === "Escape" && document.body.dataset.expanded === "true") { backend?.exitPreviewFullscreen(); playerExpanded(false); } });
new ResizeObserver(syncPlayerLayout).observe($("player-slot"));
new MutationObserver(syncPlayerLayout).observe(document.body, {subtree:true,attributes:true,attributeFilter:["open","hidden","data-player","data-expanded"]});
window.addEventListener("resize", syncPlayerLayout);
document.querySelector("main").addEventListener("scroll", syncPlayerLayout, { passive: true });
document.addEventListener("visibilitychange", syncPlayerLayout);
function control(action, id = "", value = undefined) { if (["pause", "resume", "clear"].includes(action)) notice(""); backend?.queueControl(JSON.stringify({ action, id, value })); }
function jobButton(text, action, id) { const button = element("button", "job-action", text); button.addEventListener("click", () => control(action, id)); return button; }
function jobDetail(job) {
  selectedJob = job.id; setText("log-heading", `รายละเอียด · ${job.title}`);
  const r = job.request;
  setText("log", [r.url, `รูปแบบ: ${r.mode} · ความละเอียด: ${r.quality}`, `โฟลเดอร์: ${r.folder}`, `ช่วง: ${r.start || "เริ่มต้น"} – ${r.end || "จบคลิป"}`, `เสียง: ${r.track || r.language || "อัตโนมัติ"}`, job.error, ...(job.logs || [])].filter(Boolean).join("\n"));
}
function renderQueue(data) {
  queue = data;
  downloadLabel();
  $("concurrency").value = String(data.concurrency);
  setText("queue-pause", data.paused ? "ดาวน์โหลดต่อ" : "หยุดพัก");
  $("queue-pause").setAttribute("aria-pressed", String(data.paused));
  document.querySelector(".queue-controls").dataset.paused = String(data.paused);
  setText("queue-help", data.paused ? "พักรายการอยู่ · กดดาวน์โหลดต่อเพื่อเริ่มรายการที่รอ" : "หยุดพักจะให้รายการที่เริ่มแล้วโหลดต่อจนเสร็จ");
  const running = data.jobs.filter(j => activeStates.includes(j.state));
  const pending = data.jobs.filter(j => j.state === "queued").length;
  const errors = data.jobs.filter(j => j.state === "error").length;
  const completed = data.jobs.filter(j => j.state === "success").length;
  const summary = `กำลังทำ ${running.length} · รอ ${pending} · เสร็จ ${completed}${errors ? ` · ไม่สำเร็จ ${errors}` : ""}`;
  if ($("queue-summary").textContent !== summary) setText("queue-summary", summary);
  setText("queue-jump-count", running.length + pending);
  badge(data.paused ? "หยุดพักอยู่" : running.length ? "กำลังทำงาน" : pending ? "รอคิว" : errors ? "มีรายการไม่สำเร็จ" : completed ? "เสร็จแล้ว" : "", running.length ? "busy" : errors ? "error" : completed ? "success" : "");
  $("state-badge").hidden = !$("state-badge").textContent;
  const filter = $("queue-filter").value;
  const visible = data.jobs.filter(j => filter === "all" || filter === "active" && activeStates.includes(j.state) || filter === "error" && ["error", "cancelled"].includes(j.state) || j.state === filter);
  const list = $("queue-list");
  list.dataset.empty = String(!data.jobs.length);
  const ids = visible.map(j => j.id).join(",");
  if (list.dataset.ids !== ids) {
    list.dataset.ids = ids; list.replaceChildren();
    for (const job of visible) {
      const row = element("article", "queue-job"); row.dataset.id = job.id;
      row.append(element("h3", "job-title"), element("p", "job-meta"), element("p", "job-status"));
      const bar = element("div", "job-track"); bar.setAttribute("role", "progressbar"); bar.setAttribute("aria-label", "ความคืบหน้างาน"); bar.setAttribute("aria-valuemin", "0"); bar.setAttribute("aria-valuemax", "100"); bar.append(element("div", "job-fill"));
      row.append(bar, element("div", "job-actions")); list.append(row);
    }
    if (!visible.length) {
      if (data.jobs.length) list.append(element("p", "empty-history", "ไม่มีรายการในสถานะนี้"));
      else {
        const empty = element("div", "queue-empty");
        const symbol = element("div", "empty-symbol");
        symbol.innerHTML = '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 5v15m-6-6 6 6 6-6M5 22v5h22v-5"/></svg>';
        empty.append(symbol, element("p", "", "ผลและความคืบหน้าจะแสดงที่นี่")); list.append(empty);
      }
    }
  }
  visible.forEach((job, i) => {
    const row = list.children[i], r = job.request;
    const title = row.querySelector(".job-title");
    title.title = job.title;
    title.textContent = job.title === r.url ? (job.files?.length ? job.files[0].split(/[\\/]/).pop() : `รายการที่ ${data.jobs.findIndex(j => j.id === job.id) + 1} · ${new URL(r.url).hostname}`) : job.title;
    row.querySelector(".job-meta").textContent = [r.mode === "thumbnail" ? "ภาพปก JPG" : r.mode === "vorbis" ? "OGG" : r.mode.toUpperCase(), formats.video.includes(r.mode) ? (r.quality === "best" ? "ดีที่สุด" : r.quality + "p") : "", r.start || r.end ? `${r.start || "0"}–${r.end || "จบ"}` : "", r.language || r.track, r.embed ? "ฝังปก" : "", r.thumbnail ? (r.embed ? "+ PNG" : "+ JPG") : ""].filter(Boolean).join(" · ");
    const bar = row.querySelector(".job-track");
    const hasProgress = job.state === "running" && Number.isFinite(job.progress) && job.progress > 0;
    const percent = hasProgress ? Math.round(job.progress) : 0;
    row.querySelector(".job-status").textContent = job.state === "running"
      ? [stateNames[job.state], hasProgress ? `${percent}%` : "กำลังรอข้อมูลความคืบหน้า", bytes(job.speed),
        Number.isFinite(job.eta) ? "เหลือ " + duration(job.eta) : ""].filter(Boolean).join(" · ")
      : stateNames[job.state] + (job.error ? " · " + friendlyError(job.error) : "");
    bar.hidden = !activeStates.includes(job.state);
    if (hasProgress) bar.setAttribute("aria-valuenow", String(percent));
    else bar.removeAttribute("aria-valuenow");
    bar.firstElementChild.style.transform = hasProgress ? `scaleX(${job.progress / 100})` : "";
    if (row.dataset.state !== job.state) {
      row.dataset.state = job.state;
      const actions = row.querySelector(".job-actions"); actions.replaceChildren();
      const detail = element("button", "job-action", "รายละเอียด"); detail.addEventListener("click", () => { const current = queue.jobs.find(j => j.id === job.id); if (current) jobDetail(current); $("job-details").showModal(); }); actions.append(detail);
      if (job.state === "queued") actions.append(jobButton("ขึ้น ↑", "up", job.id), jobButton("ลง ↓", "down", job.id), jobButton("ยกเลิก", "cancel", job.id));
      else if (["running", "processing"].includes(job.state)) actions.append(jobButton("ยกเลิก", "cancel", job.id));
      else if (["error", "cancelled"].includes(job.state)) actions.append(jobButton("ลองใหม่", "retry", job.id), jobButton("นำออก", "remove", job.id));
      else if (job.state === "success") { const open = element("button", "job-action", "แสดงไฟล์"); open.addEventListener("click", () => backend?.revealFile(job.files[0])); actions.append(open, jobButton("นำออก", "remove", job.id)); }
    }
  });
  if (selectedJob) { const job = data.jobs.find(j => j.id === selectedJob); if (job) jobDetail(job); else selectedJob = ""; }
}
function selectionChanged() {
  const checks = [...$("collection-list").querySelectorAll('input[type="checkbox"]')];
  const count = checks.filter(c => c.checked).length;
  setText("selection-count", `เลือก ${count} / ${checks.length} คลิป`);
  $("collection-add").disabled = !count || !available || busy;
  $("collection-all").checked = count > 0 && count === checks.length;
  $("collection-all").indeterminate = count > 0 && count < checks.length;
}
function readCollection() {
  if (!backend || busy || !collectionSource) return;
  setText("collection-info", "กำลังอ่านรายการ…");
  backend.start(JSON.stringify({ action: "collection", url: collectionSource, limit: Number($("collection-limit").value), channel_tab: $("channel-tab").value }));
}
function renderCollection(info, limit) {
  const previous = new Set([...$("collection-list").querySelectorAll("input:checked")].map(c => c.dataset.url));
  collectionEntries = info.entries || [];
  $("collection-list").replaceChildren();
  setText("collection-heading", info.title);
  setText("collection-info", `พบ ${collectionEntries.length} คลิปที่เปิดอ่านได้ จาก ${limit} รายการแรก · เปลี่ยนจำนวนแล้วอ่านใหม่เพื่อดูเพิ่ม`);
  collectionEntries.forEach((entry, index) => {
    const label = element("label", "collection-entry");
    const check = element("input"); check.type = "checkbox"; check.dataset.url = entry.url; check.dataset.index = String(index); check.checked = previous.has(entry.url); check.addEventListener("change", selectionChanged);
    label.append(check, element("span", "", entry.title), element("small", "", entry.duration ? duration(entry.duration) : "")); $("collection-list").append(label);
  });
  if (!collectionEntries.length) $("collection-list").append(element("p", "empty-history", "ไม่พบคลิปที่เปิดอ่านได้ในรายการนี้"));
  selectionChanged();
}
function friendlyError(message) {
  if (/sign in|not a bot|cookies/i.test(message)) return "ต้นทางขอให้ยืนยันการเข้าถึง ดูรายละเอียดหรือลองคลิปสาธารณะอื่น";
  if (/requested format.*not available/i.test(message)) return "ไม่มีรูปแบบ / แทร็ก / ภาษาเสียงที่เลือกในคลิปนี้";
  if (/unsupported url/i.test(message)) return "ลิงก์นี้ยังไม่รองรับ ลองลิงก์หน้าคลิปโดยตรง";
  return String(message || "").slice(0, 500);
}
function appUpdate(data) {
  const check = $("app-update-check"), dialog = $("app-update-dialog");
  const status = $("app-update-status"), apply = $("app-update-apply"), later = $("app-update-later");
  const progress = $("app-update-progress");
  const working = ["downloading", "progress"].includes(data.state);
  const checking = data.state === "checking";
  const toolWorking = data.state === "tool-installing";
  const tool = data.tool || {};
  const toolStatus = $("tool-update-status");
  const toolText = tool.error ? `yt-dlp: ตรวจสอบไม่ได้ · ${tool.error}` :
    tool.version ? `yt-dlp: ${tool.current ? tool.current + (tool.newer ? " → " + tool.version : " · รุ่นล่าสุด") : "รุ่นล่าสุด " + tool.version}` : "";
  const deferred = data.state === "available" && tool.available && !data.manual;
  setText("tool-update-status", data.toolMessage ||
    (toolWorking ? "กำลังอัปเดต yt-dlp…" :
      deferred ? toolText + " · ตรวจอีกครั้งหลังอัปเดตแอป" : toolText));
  toolStatus.hidden = !toolStatus.textContent;
  progress.hidden = !working || data.percent === 100;
  if (data.state === "progress") progress.value = data.percent;
  else progress.removeAttribute("value");
  const showVersions = working || ["available", "apply-error"].includes(data.state);
  check.disabled = checking || working || toolWorking;
  apply.disabled = later.disabled = check.disabled;
  $("app-update-versions").hidden = $("app-update-asset").hidden = !showVersions;
  apply.dataset.action = showVersions && !data.manual ? "app" : tool.available ? "tool" : showVersions ? "manual" : "";
  apply.hidden = !apply.dataset.action || toolWorking;
  setText("app-update-apply", {app: "อัปเดตแอปและเปิดใหม่", tool: "อัปเดต yt-dlp", manual: "เปิดหน้าดาวน์โหลด"}[apply.dataset.action] || "อัปเดต");
  setText("app-update-heading", showVersions ? "พบ NZN-YT-DW รุ่นใหม่" : "ตรวจสอบอัปเดต");
  setText("app-update-later", showVersions ? "ไว้ภายหลัง" : "ปิด");
  status.hidden = data.state === "available" || toolWorking;
  status.dataset.error = String(data.state.endsWith("-error"));
  if (checking) setText("app-update-status", "กำลังตรวจรุ่นของ NZN-YT-DW และ yt-dlp…");
  else if (data.state === "current") setText("app-update-status", "คุณใช้ NZN-YT-DW รุ่นล่าสุดแล้ว");
  else if (data.state === "check-error") setText("app-update-status", `ตรวจสอบอัปเดตไม่ได้ · ${data.message}`);
  else if (data.state === "available") {
    setText("app-update-current", `v${data.current}`);
    setText("app-update-next", `v${data.version}`);
    setText("app-update-asset", data.asset);
  } else {
    const message = data.state === "apply-error" ? data.message :
      data.percent === 100 ? "กำลังตรวจ SHA-256 และเตรียมเปิดแอปใหม่…" :
      "กำลังดาวน์โหลดอัปเดต…";
    if (status.textContent !== message) setText("app-update-status", message);
  }
  if (!dialog.open) dialog.showModal();
  if (data.state === "apply-error") apply.focus();
  else if (!checking && !working && !toolWorking) later.focus();
}
function receive(raw) {
  const { kind: event, data } = JSON.parse(raw);
  if (event === "init") {
    available = Boolean(data.tools["yt-dlp"]); renderFolder(data.folder); lock(false);
    setText("app-version", `v${data.version}`);
    $("app-update-check").disabled = false;
    const missing = Object.entries(data.tools).filter(([, exists]) => !exists).map(([name]) => name);
    setText("tools-status", missing.length ? `ขาดเครื่องมือ: ${missing.join(", ")}` : "เครื่องมือพร้อมใช้งาน");
    if (missing.length) notice("กรุณาติดตั้ง NZN-YT-DW รุ่นที่รวมเครื่องมือครบ");
    if (data.platform === "darwin") { $("command-open").title = "คำสั่งลัด ⌘K"; }
    backend?.uiReady();
    if (!previewTimer) tryAutoPreview();
  } else if (event === "appUpdate") appUpdate(data);
  else if (event === "previewOpened") {
    document.body.dataset.player = "true"; $("inline-player").hidden = false;
    $("inline-player").scrollIntoView({ block: "nearest" });
    setText("preview-status", "กำลังเปิดเครื่องเล่น…"); syncPlayerLayout();
  } else if (event === "previewClosed") {
    delete document.body.dataset.player; $("inline-player").hidden = true; playerExpanded(false);
    if (!$("play-preview").hidden) $("play-preview").focus();
  } else if (event === "previewExpanded") playerExpanded(data);
  else if (event === "previewStatus") {
    setText("preview-status", data.text); $("preview-status").title = data.text; $("preview-status").dataset.error = String(data.error);
  } else if (event === "queue") renderQueue(data);
  else if (event === "enqueued") {
    const resuming = resumeAfterEnqueue;
    if (resuming) { resumeAfterEnqueue = false; control("resume"); }
    notice(resuming && !data.count ? "เริ่มดาวน์โหลดรายการที่รอแล้ว" : `เพิ่ม ${data.count} รายการแล้ว${data.duplicates ? ` · ข้าม ${data.duplicates} รายการที่ซ้ำ` : ""}${resuming ? " · เริ่มดาวน์โหลดแล้ว" : queue.paused ? " · กดดาวน์โหลดต่อเพื่อเริ่ม" : ""}`, "info");
  }
  else if (event === "folder") renderFolder(data);
  else if (event === "clipboard") { $("url").value = data.trim(); $("url").dispatchEvent(new Event("input")); $("url").focus(); }
  else if (event === "started") {
    action = data.action; selectedJob = ""; logLines = []; lock(true);
    if (action === "analyze" && data.url === $("url").value.trim() && !metadataTitle) setText("video-title", "กำลังอ่านข้อมูลคลิป…");
    notice(labels[action], "info"); log(labels[action]);
  }
  else if (event === "log") log(data);
  else if (event === "cancelling") { $("cancel").disabled = true; notice("กำลังหยุดอ่านข้อมูล", "info"); }
  else if (event === "notice") { resumeAfterEnqueue = false; notice(data); }
  else if (event === "job-result" && data.state === "error") notice(friendlyError(data.message));
  else if (event === "result") {
    lock(false); renderQueue(queue);
    if (data.action === "analyze" && data.url !== $("url").value.trim()) {
      notice("");
      if (!previewTimer) tryAutoPreview();
      return;
    }
    if (data.state === "success") {
      notice("");
      if (data.action === "analyze" && data.url === $("url").value.trim()) { metadataUrl = data.url; renderMetadata(data.metadata); }
      if (data.action === "collection") renderCollection(data.metadata, data.limit);
    } else if (data.state === "error") {
      const message = friendlyError(data.message);
      notice(message); log(data.message);
      if (data.action === "analyze" && data.url === $("url").value.trim() && !metadataTitle) {
        setText("video-title", "อ่านข้อมูลคลิปไม่สำเร็จ");
        setText("video-meta", message);
      }
      if (data.action === "collection") setText("collection-info", message);
    } else {
      notice("หยุดอ่านข้อมูลแล้ว", "info");
      if (data.action === "analyze" && data.url === $("url").value.trim() && !metadataTitle) setText("video-title", "หยุดอ่านข้อมูลแล้ว");
      if (action === "collection") setText("collection-info", "หยุดอ่านรายการแล้ว กดอ่านรายการเพื่อลองใหม่");
    }
    if (!previewTimer) tryAutoPreview();
  }
}
$("source-form").addEventListener("submit", event => { event.preventDefault(); $("commands").close(); start("analyze"); });
$("download").addEventListener("click", () => start("download"));
$("app-update-check").addEventListener("click", () => backend?.checkAppUpdate());
$("app-update-apply").addEventListener("click", () => {
  const update = $("app-update-apply").dataset.action;
  if (update === "app") backend?.applyAppUpdate();
  else if (update === "tool") backend?.applyToolUpdate();
  else if (update === "manual") backend?.openAppReleases();
});
$("app-update-later").addEventListener("click", () => $("app-update-dialog").close());
$("app-update-dialog").addEventListener("cancel", event => { if ($("app-update-later").disabled) event.preventDefault(); });
$("app-update-dialog").addEventListener("close", () => ($("commands").open ? $("app-update-check") : $("command-open")).focus());
$("cancel").addEventListener("click", () => backend?.cancel());
$("choose-folder").addEventListener("click", () => { $("commands").close(); backend?.chooseFolder(); });
$("open-folder").addEventListener("click", () => backend?.openFolder());
$("paste").addEventListener("click", () => backend?.paste());
$("url").addEventListener("input", sourceChanged);
for (const radio of document.querySelectorAll('[name="mode"]')) radio.addEventListener("change", formatChanged);
$("file-format").addEventListener("change", () => { embedStatus(); qualityHelp(); advancedStatus(); downloadLabel(); });
for (const id of ["embed-cover", "save-thumbnail"]) $(id).addEventListener("change", embedStatus);
$("advanced-open").addEventListener("click", () => { $("commands").close(); $("advanced-dialog").showModal(); });
$("advanced-close").addEventListener("click", () => $("advanced-dialog").close());
function advancedStatus() {
  const settings = options();
  const count = Number(settings.mode !== formats[kind()][0]) + Number(kind() === "video" && settings.quality !== "best") + Number(Boolean(settings.start || settings.end)) + Number(Boolean(settings.language || settings.track)) + Number(settings.thumbnail) + Number(settings.embed);
  $("advanced-count").hidden = !count;
  setText("advanced-count", `${count} ตัวเลือก`);
  $("advanced-reset").disabled = count === 0 && $("quality").value === "best";
}
$("advanced-reset").addEventListener("click", resetAdvanced);
$("advanced-dialog").querySelector(".advanced-content").addEventListener("change", () => { $("advanced-feedback").hidden = true; advancedStatus(); });
$("advanced-dialog").addEventListener("close", advancedStatus);
$("log-open").addEventListener("click", () => $("job-details").showModal());
$("log-close").addEventListener("click", () => $("job-details").close());
$("queue-manage-open").addEventListener("click", () => $("queue-manage").showModal());
$("queue-manage-close").addEventListener("click", () => $("queue-manage").close());
$("paused-download-close").addEventListener("click", () => $("paused-download").close());
$("paused-download").addEventListener("close", () => { pausedEntries = null; });
for (const [id, resume] of [["paused-download-start", true], ["paused-download-add", false]]) $(id).addEventListener("click", () => {
  if (!pausedEntries) return;
  if (addJobs(pausedEntries, resume)) $("paused-download").close();
});
$("queue-jump").addEventListener("click", () => {
  $("activity-heading").focus({ preventScroll: true });
  $("activity-pane").scrollIntoView({ block: "start" });
});
$("queue-pause").addEventListener("click", () => control(queue.paused ? "resume" : "pause"));
$("stop-all").addEventListener("click", () => control("stop-all"));
$("retry-all").addEventListener("click", () => control("retry-all"));
$("clear-queue").addEventListener("click", () => control("clear"));
$("concurrency").addEventListener("change", () => control("concurrency", "", Number($("concurrency").value)));
$("queue-filter").addEventListener("change", () => renderQueue(queue));
$("browse").addEventListener("click", () => { $("commands").close();
  const values = urls(true); if (!values) { $("url").focus(); return; }
  if (collectionSource !== values[0]) { collectionEntries = []; $("collection-list").replaceChildren(); setText("collection-heading", "เลือกคลิปจาก Playlist / ช่อง"); selectionChanged(); }
  collectionSource = values[0]; $("collection").showModal(); readCollection();
});
$("collection-close").addEventListener("click", () => $("collection").close());
$("collection-read").addEventListener("click", readCollection);
$("collection-all").addEventListener("change", () => { for (const check of $("collection-list").querySelectorAll("input")) check.checked = $("collection-all").checked; selectionChanged(); });
$("collection-add").addEventListener("click", () => { const entries = [...$("collection-list").querySelectorAll("input:checked")].map(check => collectionEntries[Number(check.dataset.index)]); if (!entries.length) return; if (options().track) { setText("collection-info", "เลือกภาษาเสียงหรือเสียงอัตโนมัติแทนแทร็กเฉพาะ ก่อนเพิ่มคลิปจากรายการ"); return; } $("collection").close(); requestDownload(entries); });
$("command-open").addEventListener("click", () => $("commands").showModal());
$("command-close").addEventListener("click", () => $("commands").close());
document.addEventListener("keydown", event => { if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") { event.preventDefault(); if ($("commands").open) $("commands").close(); else if (!document.querySelector("dialog[open]")) $("commands").showModal(); } });
for (const [unit, count] of Object.entries(wheelLimits)) {
  const wheel = $(`time-${unit}`);
  wheel.replaceChildren(...Array.from({ length: count }, (_, value) => {
    const option = element("button", "wheel-option", String(value).padStart(2, "0"));
    option.type = "button"; option.tabIndex = -1; option.id = `wheel-${unit}-${value}`; option.dataset.value = String(value); option.setAttribute("role","option");
    option.addEventListener("click", () => { setWheelValue(unit,value,true); wheel.focus({preventScroll:true}); });
    return option;
  }));
  wheel.addEventListener("scroll", () => {
    if (!$("time-dialog").open) return;
    const value = Math.round(wheel.scrollTop / wheelRowHeight(unit));
    if (value !== draftTime[unit]) setWheelValue(unit,value,true,false);
  }, {passive:true});
  wheel.addEventListener("keydown", event => {
    const steps = {ArrowUp:-1,ArrowDown:1,PageUp:-10,PageDown:10};
    if (Object.hasOwn(steps,event.key) || ["Home","End"].includes(event.key)) {
      event.preventDefault(); setWheelValue(unit,event.key === "Home" ? 0 : event.key === "End" ? count-1 : draftTime[unit]+steps[event.key],true);
    } else if (["ArrowLeft","ArrowRight"].includes(event.key)) {
      event.preventDefault(); const units = Object.keys(wheelLimits), index = units.indexOf(unit);
      $(`time-${units[Math.max(0,Math.min(2,index+(event.key === "ArrowLeft" ? -1 : 1)))]}`).focus({preventScroll:true});
    }
  });
}
for (const prefix of ["start", "end"]) $(`range-${prefix}`).addEventListener("click", () => openTimePicker(prefix));
$("time-until-end").addEventListener("change", () => {
  for (const unit of Object.keys(wheelLimits)) setWheelValue(unit,draftTime[unit]);
  updateTimePreview();
});
$("time-dialog").addEventListener("close", () => {
  $(`range-${editingTime}`).setAttribute("aria-expanded", "false");
  $(`range-${editingTime}`).focus({preventScroll:true});
});
$("time-close").addEventListener("click", () => $("time-dialog").close());
$("time-cancel").addEventListener("click", () => $("time-dialog").close());
$("time-apply").addEventListener("click", () => {
  for (const unit of Object.keys(wheelLimits)) {
    const value = Math.round($(`time-${unit}`).scrollTop / wheelRowHeight(unit));
    setWheelValue(unit,value,value !== draftTime[unit]);
  }
  const value = draftTime.hours * 3600 + draftTime.minutes * 60 + draftTime.seconds;
  setTime(editingTime, editingTime === "end" && $("time-until-end").checked ? null : value);
  $("advanced-feedback").hidden = true;
  rangeStatus(); advancedStatus(); $("time-dialog").close();
});
renderTimeChoices();
formatChanged();
renderQueue(queue);
if (typeof qt !== "undefined" && typeof QWebChannel !== "undefined") new QWebChannel(qt.webChannelTransport, channel => { backend = channel.objects.backend; backend.message.connect(receive); backend.initialize(); });
else { setText("folder", "เปิดแอป NZN-YT-DW เพื่อดาวน์โหลด"); setText("tools-status", "โหมดดูตัวอย่างหน้าจอ"); for (const id of ["analyze", "browse", "paste", "choose-folder", "open-folder", "queue-pause", "stop-all", "retry-all", "clear-queue", "concurrency", "collection-read"]) $(id).disabled = true; }

// Command key on Mac; existing Ctrl shortcuts remain available on Windows.
document.addEventListener("keydown", event => { if (event.metaKey && event.key === "Enter" && !document.querySelector("dialog[open]")) { event.preventDefault(); start("download"); } });
