package th.ntdpz.ytdw.prototype.engine

import android.content.Context
import android.net.Uri
import org.json.JSONObject
import th.ntdpz.ytdw.core.*
import th.ntdpz.ytdw.prototype.storage.DownloadsWriter
import java.io.File
import java.net.InetAddress
import java.util.UUID
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/** One bounded prototype job. Network inputs never enter FFmpeg; only owned local files do. */
class DownloadJobEngine(private val context: Context) {
    private val cancelled = AtomicBoolean(false)
    private val metadata = YtDlpMetadataProbe(context)
    private val media = LocalMediaEngine()
    private val deadline = System.nanoTime() + TimeUnit.MINUTES.toNanos(20)
    fun cancel() { cancelled.set(true); metadata.cancel(); media.cancel() }
    private fun inactive(): Boolean = cancelled.get() || System.nanoTime() > deadline
    private fun checkActive() {
        check(!cancelled.get()) { "ยกเลิกดาวน์โหลด" }
        check(System.nanoTime() <= deadline) { "ต้นแบบจำกัดงานละ 20 นาที" }
    }

    suspend fun execute(request: Request, phase: suspend (State) -> Unit): Uri {
        require(request.destination == "downloads") { "ต้นแบบยังไม่รองรับโฟลเดอร์อื่น" }
        val work = File(context.cacheDir, "queue-job-${UUID.randomUUID()}")
        check(work.mkdir()) { "สร้างพื้นที่ชั่วคราวไม่สำเร็จ" }
        try {
            checkActive()
            val plan = metadata.extract(request).plan
            val downloader = PinnedHttpsDownloader(PublicDestination { InetAddress.getAllByName(it).toList() })
            fun download(url: String, name: String): File {
                checkActive()
                val output = File(work, name)
                // Prototype resource bound, not an attempt to reduce supported codecs.
                downloader.download(url, output, 250L * 1024 * 1024, ::inactive)
                return output
            }
            val video = plan.video?.let { download(it.url, "video.mp4") }
            val audio = download(plan.audio.url, "audio-source")
            checkActive()
            phase(State.PROCESSING)
            val extension = request.format.name.lowercase()
            val output = File(work, "result.$extension")
            val args = if (request.format == Format.MP4) {
                if (plan.merge) listOf("-i", video!!.path, "-i", audio.path, "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", output.path)
                else listOf("-i", audio.path, "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", output.path)
            } else {
                val quality = request.audioQuality.bitrateKbps?.let { listOf("-b:a", "${it}k") } ?: listOf("-q:a", "2")
                listOf("-i", audio.path, "-vn", "-c:a", "libmp3lame") + quality + output.path
            }
            media.run(listOf("-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-protocol_whitelist", "file,pipe") + args)
            checkActive()
            val streams = JSONObject(media.run(listOf("-v", "error", "-protocol_whitelist", "file,pipe",
                "-show_streams", "-of", "json", output.path), probe = true)).getJSONArray("streams")
            if (request.format == Format.MP4) {
                check((0 until streams.length()).map { streams.getJSONObject(it).getString("codec_type") }.toSet() == setOf("video", "audio")) {
                    "MP4 ไม่มีภาพและเสียงครบ"
                }
            } else check(streams.length() == 1 && streams.getJSONObject(0).getString("codec_name") == "mp3") { "ผลแปลงไม่ใช่ MP3" }
            checkActive()
            phase(State.SAVING)
            val id = YouTubeInput.resourceKey(request.url).substringAfter(':')
            return DownloadsWriter(context).save(output, "yt-dw-$id-${UUID.randomUUID().toString().take(8)}.$extension",
                if (request.format == Format.MP4) "video/mp4" else "audio/mpeg", ::inactive)
        } finally {
            work.listFiles()?.forEach { it.delete() }
            work.delete() // This job's random app-cache directory only.
        }
    }
}
