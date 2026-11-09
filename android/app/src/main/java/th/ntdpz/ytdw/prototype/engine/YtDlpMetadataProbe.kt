package th.ntdpz.ytdw.prototype.engine

import android.content.Context
import org.json.JSONObject
import th.ntdpz.ytdw.core.MediaPlan
import th.ntdpz.ytdw.core.MediaPlanner
import th.ntdpz.ytdw.core.Request
import th.ntdpz.ytdw.core.StreamFormat
import java.io.ByteArrayOutputStream
import java.io.File
import java.security.MessageDigest
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/** Developer-only extraction probe. It never downloads media or writes metadata to shared storage. */
class YtDlpMetadataProbe(private val context: Context) {
    data class Result(val id: String, val formatCount: Int, val plan: MediaPlan)
    private val cancelled = AtomicBoolean(false)
    @Volatile private var process: OwnedPythonProcess? = null
    @Volatile private var proxy: LoopbackConnectProxy? = null
    fun cancel() { cancelled.set(true); proxy?.close(); process?.stop() }

    fun extract(request: Request): Result {
        check(!cancelled.get()) { "ยกเลิกการตรวจ metadata" }
        val base = File(context.noBackupFilesDir, "offline-probe/2026.08.19")
        val bins = File(context.applicationInfo.nativeLibraryDir)
        val python = File(bins, "libpython.so")
        val qjs = File(bins, "libqjs.so")
        val ytdlp = File(base, "yt-dlp")
        val runtime = File(base, "python/usr")
        require(python.isFile && qjs.isFile && ytdlp.isFile && runtime.isDirectory) {
            "ต้องตรวจเครื่องมือ offline ก่อน"
        }
        fun digest(file: File): String {
            val sha = MessageDigest.getInstance("SHA-256")
            file.inputStream().use { input ->
                val bytes = ByteArray(64 * 1024)
                while (true) { val n = input.read(bytes); if (n < 0) break; sha.update(bytes, 0, n) }
            }
            return sha.digest().joinToString("") { "%02x".format(it) }
        }
        val manifest = JSONObject(context.assets.open("tools/manifest.json").bufferedReader().use { it.readText() })
        val executables = manifest.getJSONObject("executables")
        check(digest(ytdlp) == manifest.getString("ytdlp_sha256") &&
            digest(python) == executables.getString("libpython.so") &&
            digest(qjs) == executables.getString("libqjs.so")) { "checksum ของเครื่องมือไม่ตรง" }
        // Python's socket API is restricted to this authenticated loopback broker.
        // This is defense in depth for the pinned Python process, not an OS sandbox.
        val guard = File(base, "network-guard").apply { mkdirs() }
        File(guard, "sitecustomize.py").writeText("""
            import os, socket
            _port = int(os.environ['YTDW_PROXY_PORT'])
            _connect = socket.socket.connect
            _connect_ex = socket.socket.connect_ex
            def _allowed(address):
                return isinstance(address, tuple) and len(address) >= 2 and address[0] == '127.0.0.1' and address[1] == _port
            def _guarded(self, address):
                if not _allowed(address):
                    raise OSError('direct network disabled')
                return _connect(self, address)
            def _guarded_ex(self, address):
                if not _allowed(address):
                    return 13
                return _connect_ex(self, address)
            socket.socket.connect = _guarded
            socket.socket.connect_ex = _guarded_ex
        """.trimIndent() + "\n")
        LoopbackConnectProxy().use { broker ->
            proxy = broker
            val args = listOf(python.path, ytdlp.path, "--ignore-config", "--no-plugin-dirs",
                "--no-cache-dir", "--no-playlist", "--skip-download", "--dump-single-json",
                "--js-runtimes", "quickjs:${qjs.path}", "--proxy", broker.url, "--", request.url)
            val builder = ProcessBuilder(args)
            builder.environment().apply {
                clear()
                put("LD_LIBRARY_PATH", "$runtime/lib")
                put("PYTHONHOME", runtime.path)
                put("PYTHONPATH", guard.path)
                put("PYTHONNOUSERSITE", "1")
                put("SSL_CERT_FILE", "$runtime/etc/tls/cert.pem")
                put("HOME", base.path)
                put("TMPDIR", context.cacheDir.path)
                put("PATH", "${bins.path}:/system/bin")
                put("YTDW_PROXY_PORT", java.net.URI(broker.url).port.toString())
                for (name in listOf("http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")) put(name, broker.url)
                put("NO_PROXY", ""); put("no_proxy", "")
            }
            val guardCheck = ProcessBuilder(python.path, "-c", """
                import socket
                assert socket.socket.connect.__name__ == '_guarded'
                try:
                    socket.socket().connect(('127.0.0.1', 1))
                    raise AssertionError('direct connect was allowed')
                except OSError as error:
                    assert 'direct network disabled' in str(error)
            """.trimIndent())
            guardCheck.environment().apply { clear(); putAll(builder.environment()) }
            val guardProcess = guardCheck.start()
            try {
                check(guardProcess.waitFor(10, TimeUnit.SECONDS) && guardProcess.exitValue() == 0) {
                    "Python network guard ไม่ทำงาน"
                }
            } finally { if (guardProcess.isAlive) guardProcess.destroyForcibly() }
            check(!cancelled.get()) { "ยกเลิกการตรวจ metadata" }
            val owned = OwnedPythonProcess.start(builder, context.cacheDir)
            val child = owned.process
            process = owned
            val stdout = BoundedCapture(child.inputStream, 4_000_000)
            val stderr = BoundedCapture(child.errorStream, 16_000)
            stdout.start(); stderr.start()
            try {
                if (cancelled.get()) owned.stop()
                check(child.waitFor(120, TimeUnit.SECONDS)) { "yt-dlp ใช้เวลาเกิน 120 วินาที" }
                stdout.join(2_000); stderr.join(2_000)
                check(!cancelled.get()) { "ยกเลิกการตรวจ metadata" }
                check(!stdout.overflow && !stderr.overflow) { "metadata/log ใหญ่เกินกำหนด" }
                val diagnostic = stderr.value().replace(broker.url, "[proxy]")
                    .replace(Regex("https?://[^\\s]+"), "[url]").takeLast(700)
                check(child.exitValue() == 0) { "yt-dlp วิเคราะห์คลิปไม่สำเร็จ (exit ${child.exitValue()}): $diagnostic" }
                val root = JSONObject(stdout.value())
                val expected = th.ntdpz.ytdw.core.YouTubeInput.resourceKey(request.url).substringAfter(':')
                check(root.optString("id") == expected && root.optString("_type", "video") == "video") {
                    "metadata ไม่ใช่คลิปที่ขอ"
                }
                val formats = root.getJSONArray("formats")
                require(formats.length() <= 500) { "รูปแบบสื่อมากเกินไป" }
                val items = (0 until formats.length()).map { index ->
                    val f = formats.getJSONObject(index)
                    StreamFormat(
                        id = f.optString("format_id"), url = f.optString("url"),
                        protocol = f.optString("protocol"), container = f.optString("ext"),
                        videoCodec = f.optString("vcodec", "none"), audioCodec = f.optString("acodec", "none"),
                        height = f.optInt("height").takeIf { it > 0 },
                        bitrateKbps = f.optDouble("tbr").takeIf { !it.isNaN() },
                        fragments = f.optJSONArray("fragments") != null,
                    )
                }
                return Result(expected, formats.length(), MediaPlanner.select(request, items))
            } finally {
                owned.close()
                stdout.join(2_000); stderr.join(2_000)
                process = null
                proxy = null
            }
        }
    }

    private class BoundedCapture(private val input: java.io.InputStream, private val limit: Int) : Thread() {
        private val bytes = ByteArrayOutputStream()
        @Volatile var overflow = false; private set
        init { isDaemon = true }
        override fun run() {
            try {
                input.use { source ->
                    val buffer = ByteArray(8192)
                    while (true) {
                        val count = source.read(buffer)
                        if (count < 0) break
                        if (bytes.size() + count <= limit) bytes.write(buffer, 0, count) else overflow = true
                    }
                }
            } catch (_: Exception) { }
        }
        fun value(): String = bytes.toString(Charsets.UTF_8.name())
    }
}
