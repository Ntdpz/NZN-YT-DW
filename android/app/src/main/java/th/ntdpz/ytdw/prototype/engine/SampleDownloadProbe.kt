package th.ntdpz.ytdw.prototype.engine

import android.content.Context
import android.net.Uri
import org.json.JSONObject
import th.ntdpz.ytdw.core.Format
import th.ntdpz.ytdw.core.PinnedHttpsDownloader
import th.ntdpz.ytdw.core.PublicDestination
import th.ntdpz.ytdw.core.Quality
import th.ntdpz.ytdw.core.Request
import th.ntdpz.ytdw.prototype.storage.DownloadsWriter
import java.io.File
import java.net.InetAddress
import java.util.UUID
import java.util.concurrent.atomic.AtomicBoolean

/** Explicit fixed-source diagnostic; deliberately independent of the user queue/scheduler. */
class SampleDownloadProbe(private val context: Context) {
    data class Result(val mp4: Uri, val mp3: Uri, val mp4Bytes: Long, val mp3Bytes: Long)
    private val cancelled = AtomicBoolean(false)
    private val metadata = YtDlpMetadataProbe(context)
    private val media = LocalMediaEngine()
    fun cancel() { cancelled.set(true); metadata.cancel(); media.cancel() }
    private fun checkActive() = check(!cancelled.get()) { "ยกเลิกการทดสอบดาวน์โหลด" }

    fun execute(log: (String) -> Unit): Result {
        val input = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
        val work = File(context.cacheDir, "sample-download-${UUID.randomUUID()}")
        check(work.mkdir()) { "สร้างพื้นที่ชั่วคราวไม่สำเร็จ" }
        val downloader = PinnedHttpsDownloader(PublicDestination { host -> InetAddress.getAllByName(host).toList() })
        try {
            fun download(url: String, name: String): File {
                checkActive()
                val target = File(work, name)
                downloader.download(url, target, 100_000_000, cancelled::get)
                return target
            }
            fun convert(args: List<String>) {
                checkActive()
                media.run(listOf("-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                    "-protocol_whitelist", "file,pipe") + args)
                checkActive()
            }
            log("ตรวจข้อมูลคลิปตัวอย่างผ่าน YouTube")
            val mp4Plan = metadata.extract(Request(input, Format.MP4, Quality.P360)).plan
            check(mp4Plan.merge) { "คลิปตัวอย่างไม่มีสตรีมแยกตามแผนทดสอบ" }
            log("ดาวน์โหลดภาพและเสียงผ่าน HTTPS ที่ตรวจปลายทาง")
            val video = download(mp4Plan.video!!.url, "video.mp4")
            val audio = download(mp4Plan.audio.url, "audio.m4a")
            val mp4 = File(work, "merged.mp4")
            convert(listOf("-i", video.path, "-i", audio.path, "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", mp4.path))
            val streams = JSONObject(media.run(listOf("-v", "error", "-show_streams", "-of", "json", mp4.path), probe = true))
                .getJSONArray("streams")
            check((0 until streams.length()).map { streams.getJSONObject(it).getString("codec_type") }.toSet() == setOf("video", "audio"))
            log("MP4 มีภาพและเสียงแล้ว")
            val mp3Plan = metadata.extract(Request(input, Format.MP3)).plan
            log("ดาวน์โหลดเสียงและแปลง MP3 ในเครื่อง")
            val source = download(mp3Plan.audio.url, "sound.${mp3Plan.audio.container}")
            val mp3 = File(work, "converted.mp3")
            convert(listOf("-i", source.path, "-vn", "-c:a", "libmp3lame", "-q:a", "2", mp3.path))
            val sound = JSONObject(media.run(listOf("-v", "error", "-show_streams", "-of", "json", mp3.path), probe = true))
                .getJSONArray("streams")
            check(sound.length() == 1 && sound.getJSONObject(0).getString("codec_name") == "mp3")
            checkActive()
            val unique = UUID.randomUUID().toString().take(8)
            val writer = DownloadsWriter(context)
            log("บันทึก MP4 ลง Download/YT-DW")
            val mp4Uri = writer.save(mp4, "yt-dw-sample-$unique.mp4", "video/mp4", cancelled::get)
            log("บันทึก MP3 ลง Download/YT-DW")
            val mp3Uri = writer.save(mp3, "yt-dw-sample-$unique.mp3", "audio/mpeg", cancelled::get)
            return Result(mp4Uri, mp3Uri, mp4.length(), mp3.length())
        } finally {
            // Unique directory created above under app cache only; never remove Downloads or backup.
            work.listFiles()?.forEach { it.delete() }
            work.delete()
        }
    }
}
