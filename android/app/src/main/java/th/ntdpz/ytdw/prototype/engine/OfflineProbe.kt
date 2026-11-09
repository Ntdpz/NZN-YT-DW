package th.ntdpz.ytdw.prototype.engine

import android.content.Context
import android.system.Os
import android.system.OsConstants
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import java.util.zip.ZipInputStream

/** Offline diagnostics only. No wrapper/updater/shell/network path is used. */
class OfflineProbe(private val context: Context) {
    private val cancelled = AtomicBoolean(false)
    @Volatile private var process: Process? = null
    private val media = LocalMediaEngine()
    fun cancel() { cancelled.set(true); process?.destroyForcibly(); media.cancel() }
    private fun checkCancelled() { check(!cancelled.get()) { "ยกเลิกการตรวจแล้ว" } }
    private fun digest(file: File): String {
        val md = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buffer = ByteArray(65536)
            while (true) { val count = input.read(buffer); if (count < 0) break; md.update(buffer, 0, count) }
        }
        return md.digest().joinToString("") { "%02x".format(it) }
    }
    private val base get() = File(context.noBackupFilesDir, "offline-probe/2026.08.19")
    private fun installArchive(name: String, info: JSONObject, target: File) {
        checkCancelled()
        val archive = File(base, name)
        context.assets.open("tools/$name").use { input -> archive.outputStream().use { input.copyTo(it) } }
        check(digest(archive) == info.getString("sha256")) { "Checksum ของเครื่องมือไม่ตรง" }
        target.mkdirs()
        val links = info.getJSONObject("symlinks")
        val root = target.canonicalPath + File.separator
        var total = 0L
        ZipInputStream(archive.inputStream().buffered()).use { zip ->
            while (true) {
                val entry = zip.nextEntry ?: break
                checkCancelled()
                val file = File(target, entry.name)
                check(file.canonicalPath.startsWith(root)) { "Archive path ไม่ปลอดภัย" }
                if (!links.has(entry.name)) {
                    if (entry.isDirectory) file.mkdirs() else {
                        file.parentFile!!.mkdirs()
                        file.outputStream().use { output ->
                            val buffer = ByteArray(65536)
                            while (true) {
                                checkCancelled()
                                val count = zip.read(buffer); if (count < 0) break
                                total += count; check(total <= 1_000_000_000L) { "Archive ใหญ่เกินกำหนด" }
                                output.write(buffer, 0, count)
                            }
                        }
                    }
                }
                zip.closeEntry()
            }
        }
        // Recreate only links declared by the pinned archive inspection, within this bundle.
        for (nameOfLink in links.keys()) {
            val link = File(target, nameOfLink)
            val destination = links.getString(nameOfLink)
            check(!File(destination).isAbsolute && destination.split('/').none { it == ".." })
            check(File(link.parentFile, destination).canonicalPath.startsWith(root))
            // Probe-owned immutable directory only; never touches user media.
            if (!java.nio.file.Files.isSymbolicLink(link.toPath())) Os.symlink(destination, link.path)
        }
        for (nameOfLink in links.keys()) check(File(target, nameOfLink).canonicalPath.startsWith(root))
    }
    private fun run(args: List<String>, env: Map<String, String>, log: (String) -> Unit): String {
        checkCancelled()
        val builder = ProcessBuilder(args).redirectErrorStream(true)
        builder.environment().apply {
            remove("PYTHONPATH"); remove("PYTHONSTARTUP"); putAll(env)
        }
        val child = builder.start()
        process = child
        if (cancelled.get()) child.destroyForcibly()
        val output = StringBuilder()
        val reader = Thread {
            try {
                child.inputStream.bufferedReader().use { input ->
                    val buffer = CharArray(4096)
                    while (true) {
                        val count = input.read(buffer); if (count < 0) break
                        synchronized(output) {
                            output.append(buffer, 0, count)
                            if (output.length > 32768) output.delete(0, output.length - 32768)
                        }
                    }
                }
            } catch (_: java.io.IOException) { /* Stream closes when a cancelled probe exits. */ }
        }.apply { isDaemon = true; start() }
        try {
            check(child.waitFor(60, TimeUnit.SECONDS)) { "เครื่องมือใช้เวลาเกิน 60 วินาที" }
            reader.join(2000)
            checkCancelled()
            val value = synchronized(output) { output.toString() }
            check(child.exitValue() == 0) { "เครื่องมือออกด้วยรหัส ${child.exitValue()}: ${value.takeLast(1200)}" }
            log(value.lineSequence().take(3).joinToString("\n"))
            return value
        } finally {
            if (child.isAlive) child.destroyForcibly()
            child.waitFor(5, TimeUnit.SECONDS)
            reader.join(2000)
            process = null
        }
    }
    fun execute(log: (String) -> Unit) {
        val lines = mutableListOf<String>()
        var passed = false
        val started = System.currentTimeMillis()
        try {
            executeInternal { line -> lines.add(line); log(line) }
            passed = true
        } catch (failure: Exception) {
            lines.add(failure.message ?: failure.javaClass.name)
            throw failure
        } finally {
            // Local diagnostic evidence only; no telemetry and no user media paths.
            val receipt = JSONObject().put("passed", passed).put("elapsed_ms", System.currentTimeMillis() - started)
                .put("page_size", Os.sysconf(OsConstants._SC_PAGESIZE)).put("lines", org.json.JSONArray(lines))
            File(context.noBackupFilesDir, "offline-probe-result.json").writeText(receipt.toString(2))
        }
    }
    private fun executeInternal(log: (String) -> Unit) {
        val manifest = JSONObject(context.assets.open("tools/manifest.json").bufferedReader().use { it.readText() })
        val pageSize = Os.sysconf(OsConstants._SC_PAGESIZE)
        log("ABI: ${manifest.getString("abi")} · page size: $pageSize bytes")
        if (pageSize >= 16384 && manifest.getJSONArray("static_16k_failures").length() > 0) {
            error("ชุด FFmpeg ไม่ผ่าน 16 KB: หยุดก่อนเรียกเครื่องมือ กรุณาสร้าง native bundle ใหม่")
        }
        check(context.noBackupFilesDir.usableSpace > 700_000_000) { "พื้นที่ไม่พอสำหรับต้นแบบ ต้องว่างมากกว่า 700 MB" }
        val bins = File(context.applicationInfo.nativeLibraryDir)
        val executables = manifest.getJSONObject("executables")
        for (name in executables.keys()) check(digest(File(bins, name)) == executables.getString(name)) { "Checksum เครื่องมือไม่ตรง: $name" }
        base.mkdirs()
        val python = File(base, "python")
        val archives = manifest.getJSONObject("archives")
        log("ตรวจ checksum และเตรียมเครื่องมือในพื้นที่แอป…")
        installArchive("libpython.zip.so", archives.getJSONObject("libpython.zip.so"), python)
        for (name in manifest.getJSONObject("media_native").keys()) {
            check(digest(File(bins, name)) == manifest.getJSONObject("media_native").getString(name)) { "Checksum FFmpegKit ไม่ตรง: $name" }
        }
        val ytdlp = File(base, "yt-dlp")
        context.assets.open("tools/yt-dlp").use { input -> ytdlp.outputStream().use { input.copyTo(it) } }
        check(digest(ytdlp) == manifest.getString("ytdlp_sha256"))
        val env = mapOf("LD_LIBRARY_PATH" to "${python.path}/usr/lib",
            "PYTHONHOME" to "${python.path}/usr", "SSL_CERT_FILE" to "${python.path}/usr/etc/tls/cert.pem",
            "HOME" to base.path, "TMPDIR" to context.cacheDir.path, "PATH" to "${bins.path}:/system/bin")
        log("FFmpeg / ffprobe")
        log(media.run(listOf("-version")).lineSequence().first())
        log(media.run(listOf("-version"), probe = true).lineSequence().first())
        val work = File(base, "synthetic").apply { mkdirs() }
        fun encode(args: List<String>) = media.run(listOf("-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-protocol_whitelist", "file,pipe") + args)
        // All sources are synthetic. -y is limited to the four exact app-owned fixture paths.
        val video = File(work, "video.mp4").path
        val audio = File(work, "audio.m4a").path
        val merged = File(work, "merged.mp4").path
        val mp3 = File(work, "converted.mp3").path
        log("สร้างสื่อจำลอง 2 วินาที → รวม MP4 ภาพและเสียง")
        encode(listOf("-f", "lavfi", "-i", "color=c=blue:s=320x240:r=15", "-t", "2", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", video))
        encode(listOf("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100", "-t", "2", "-c:a", "aac", audio))
        encode(listOf("-i", video, "-i", audio, "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", merged))
        log("แปลงเสียงเป็น MP3 ในเครื่อง")
        encode(listOf("-i", merged, "-vn", "-c:a", "libmp3lame", "-q:a", "2", mp3))
        fun streams(path: String): List<JSONObject> {
            val result = media.run(listOf("-v", "error", "-protocol_whitelist", "file,pipe", "-show_streams", "-of", "json", path), probe = true)
            val list = JSONObject(result).getJSONArray("streams")
            return (0 until list.length()).map { list.getJSONObject(it) }
        }
        check(streams(merged).map { it.getString("codec_type") }.toSet() == setOf("video", "audio"))
        check(streams(mp3).single().getString("codec_name") == "mp3")
        log("MP4 มีภาพและเสียง / MP3 ตรวจ codec ผ่าน")
        log("ทดสอบยกเลิกงาน FFmpeg จำลอง")
        media.run(listOf("-hide_banner", "-loglevel", "error", "-re", "-f", "lavfi", "-i", "sine=frequency=440", "-t", "60", "-f", "null", "-"), cancelAfterMs = 1000)
        check(streams(mp3).single().getString("codec_name") == "mp3")
        log("ยกเลิก FFmpeg ผ่าน และเรียก ffprobe ต่อได้")
        log("Python")
        run(listOf(File(bins, "libpython.so").path, "--version"), env, log)
        log("yt-dlp ที่ตรึงไว้ใน APK")
        val version = run(listOf(File(bins, "libpython.so").path, ytdlp.path, "--ignore-config", "--no-plugin-dirs", "--version"), env, log)
        check(version.trim() == "2026.08.19")
        log("QuickJS")
        run(listOf(File(bins, "libqjs.so").path, "--eval", "console.log('QuickJS ' + (1 + 1))"), env, log)
        log("ผ่านเฉพาะการรวม/แปลงสื่อจำลองบนเครื่องนี้\nยังไม่ได้ทดสอบดาวน์โหลด YouTube หรือยืนยันรองรับมือถือรุ่นอื่น")
    }
}
