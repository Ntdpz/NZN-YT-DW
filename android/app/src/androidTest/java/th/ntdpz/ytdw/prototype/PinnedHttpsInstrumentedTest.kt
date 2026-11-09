package th.ntdpz.ytdw.prototype

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import java.net.InetAddress
import java.net.Socket
import java.net.URI
import java.util.Base64
import javax.net.ssl.SSLSocket
import javax.net.ssl.SSLSocketFactory
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import th.ntdpz.ytdw.core.PinnedHttpsDownloader
import th.ntdpz.ytdw.core.PublicDestination
import th.ntdpz.ytdw.prototype.engine.LoopbackConnectProxy
import th.ntdpz.ytdw.prototype.engine.OfflineProbe
import th.ntdpz.ytdw.prototype.engine.YtDlpMetadataProbe
import th.ntdpz.ytdw.prototype.engine.LocalMediaEngine
import th.ntdpz.ytdw.prototype.engine.SampleDownloadProbe
import th.ntdpz.ytdw.prototype.storage.DownloadsWriter
import android.provider.MediaStore
import th.ntdpz.ytdw.core.Format
import th.ntdpz.ytdw.core.Quality
import th.ntdpz.ytdw.core.Request
import java.io.File
import java.util.UUID
import org.json.JSONObject

@RunWith(AndroidJUnit4::class)
class PinnedHttpsInstrumentedTest {
    @Test fun publicHttpsOnEmulatorAndPrivateUrlRejected() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val policy = PublicDestination { host -> InetAddress.getAllByName(host).toList() }
        val downloader = PinnedHttpsDownloader(policy)
        val output = context.cacheDir.resolve("pinned-https-diagnostic.part")
        assertFalse(output.exists())
        try {
            assertThrows(IllegalArgumentException::class.java) {
                downloader.download("https://127.0.0.1/private", output, 100_000)
            }
            assertFalse(output.exists())
            val size = downloader.download("https://www.google.com/robots.txt", output, 100_000)
            assertTrue(size > 0)
            assertEquals(size, output.length())
            assertTrue(output.readText().contains("User-agent"))
        } finally {
            output.delete() // Fixed test-owned cache path only.
        }
    }

    @Test fun connectProxyRequiresAuthAndRejectsPrivateBeforeTunnel() {
        LoopbackConnectProxy().use { proxy ->
            val uri = URI(proxy.url)
            fun connect(authority: String, auth: String?): String {
                Socket("127.0.0.1", uri.port).use { socket ->
                    socket.soTimeout = 15_000
                    val header = "CONNECT $authority HTTP/1.1\r\nHost: $authority\r\n" +
                        (auth?.let { "Proxy-Authorization: Basic $it\r\n" } ?: "") + "\r\n"
                    socket.getOutputStream().write(header.toByteArray())
                    val line = StringBuilder()
                    while (true) {
                        val b = socket.getInputStream().read()
                        if (b < 0 || b == 10) break
                        line.append(b.toChar())
                    }
                    return line.toString()
                }
            }
            val auth = Base64.getEncoder().encodeToString(uri.userInfo.toByteArray())
            assertTrue(connect("www.google.com:443", null).contains("407"))
            assertTrue(connect("127.0.0.1:443", auth).contains("403"))
            Socket("127.0.0.1", uri.port).use { raw ->
                raw.soTimeout = 15_000
                raw.getOutputStream().write(("CONNECT www.google.com:443 HTTP/1.1\r\n" +
                    "Proxy-Authorization: Basic $auth\r\n\r\n").toByteArray())
                val response = StringBuilder()
                while (!response.endsWith("\r\n\r\n")) {
                    val b = raw.getInputStream().read()
                    assertTrue(b >= 0 && response.length < 8192)
                    response.append(b.toChar())
                }
                assertTrue(response.toString().startsWith("HTTP/1.1 200"))
                val tls = SSLSocketFactory.getDefault().let { it as SSLSocketFactory }
                    .createSocket(raw, "www.google.com", 443, false) as SSLSocket
                tls.use {
                    val params = it.sslParameters
                    params.endpointIdentificationAlgorithm = "HTTPS"
                    it.sslParameters = params
                    it.startHandshake()
                    it.outputStream.write("GET /robots.txt HTTP/1.1\r\nHost: www.google.com\r\nConnection: close\r\n\r\n".toByteArray())
                    val data = it.inputStream.bufferedReader().readText()
                    assertTrue(data.startsWith("HTTP/1.1 200") || data.startsWith("HTTP/1.1 301"))
                }
            }
        }
        val mixed = PublicDestination { listOf(InetAddress.getByName("8.8.8.8"), InetAddress.getByName("127.0.0.1")) }
        LoopbackConnectProxy(mixed).use { proxy ->
            val uri = URI(proxy.url)
            val auth = Base64.getEncoder().encodeToString(uri.userInfo.toByteArray())
            Socket("127.0.0.1", uri.port).use { raw ->
                raw.soTimeout = 15_000
                raw.getOutputStream().write(("CONNECT media.example:443 HTTP/1.1\r\n" +
                    "Proxy-Authorization: Basic $auth\r\n\r\n").toByteArray())
                val first = raw.getInputStream().bufferedReader().readLine()
                assertTrue(first.contains("403"))
            }
        }
    }

    @Test fun bundledYtDlpExtractsPublicTestVideoThroughBroker() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        OfflineProbe(context).execute { }
        val request = Request("https://www.youtube.com/watch?v=jNQXAC9IVRw", Format.MP4, Quality.P360)
        val result = YtDlpMetadataProbe(context).extract(request)
        assertEquals("jNQXAC9IVRw", result.id)
        assertTrue(result.formatCount > 0)
        assertTrue("public test clip must provide separate streams", result.plan.merge)
        assertTrue(result.plan.audio.url.startsWith("https://"))
    }

    @Test fun realPublicVideoMergesMp4AndConvertsMp3InsideApp() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        OfflineProbe(context).execute { }
        val url = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
        val metadata = YtDlpMetadataProbe(context)
        val policy = PublicDestination { host -> InetAddress.getAllByName(host).toList() }
        val downloader = PinnedHttpsDownloader(policy)
        val media = LocalMediaEngine()
        val work = File(context.cacheDir, "real-media-${UUID.randomUUID()}")
        assertTrue(work.mkdir())
        try {
            fun get(url: String, name: String): File = File(work, name).also {
                assertTrue(downloader.download(url, it, 100_000_000) > 0)
            }
            fun run(args: List<String>) = media.run(listOf("-hide_banner", "-loglevel", "error",
                "-nostdin", "-y", "-protocol_whitelist", "file,pipe") + args)
            val mp4 = metadata.extract(Request(url, Format.MP4, Quality.P360)).plan
            assertTrue("test must exercise separate video/audio merge", mp4.merge)
            val mp4Out = File(work, "merged.mp4")
            if (mp4.merge) {
                val video = get(mp4.video!!.url, "video.mp4")
                val audio = get(mp4.audio.url, "audio.m4a")
                run(listOf("-i", video.path, "-i", audio.path, "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", mp4Out.path))
            } else {
                val combined = get(mp4.audio.url, "combined.mp4")
                run(listOf("-i", combined.path, "-c", "copy", mp4Out.path))
            }
            val mp4Streams = JSONObject(media.run(listOf("-v", "error", "-show_streams", "-of", "json", mp4Out.path), probe = true))
                .getJSONArray("streams")
            val types = (0 until mp4Streams.length()).map { mp4Streams.getJSONObject(it).getString("codec_type") }.toSet()
            assertEquals(setOf("video", "audio"), types)
            val mp3 = metadata.extract(Request(url, Format.MP3)).plan
            val source = get(mp3.audio.url, "mp3-source.${mp3.audio.container}")
            val mp3Out = File(work, "converted.mp3")
            run(listOf("-i", source.path, "-vn", "-c:a", "libmp3lame", "-q:a", "2", mp3Out.path))
            val mp3Streams = JSONObject(media.run(listOf("-v", "error", "-show_streams", "-of", "json", mp3Out.path), probe = true))
                .getJSONArray("streams")
            assertEquals("mp3", mp3Streams.getJSONObject(0).getString("codec_name"))
            assertTrue(mp4Out.length() > 1000 && mp3Out.length() > 1000)
            val writer = DownloadsWriter(context)
            val label = UUID.randomUUID().toString().take(8)
            val saved = listOf(
                writer.save(mp4Out, "yt-dw-real-test-$label.mp4", "video/mp4") to mp4Out.length(),
                writer.save(mp3Out, "yt-dw-real-test-$label.mp3", "audio/mpeg") to mp3Out.length(),
            )
            for ((uri, expectedSize) in saved) {
                context.contentResolver.query(uri, arrayOf(MediaStore.MediaColumns.SIZE,
                    MediaStore.MediaColumns.IS_PENDING), null, null, null)!!.use { cursor ->
                    assertTrue(cursor.moveToFirst())
                    assertEquals(expectedSize, cursor.getLong(0))
                    assertEquals(0, cursor.getInt(1))
                }
            }
        } finally {
            // Unique test-only cache directory; never touch shared Downloads or backup.
            work.listFiles()?.forEach { it.delete() }
            work.delete()
        }
    }

    @Test fun appSampleActionCreatesCommittedOutputs() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        OfflineProbe(context).execute { }
        val result = SampleDownloadProbe(context).execute { }
        assertTrue(result.mp4Bytes > 1000 && result.mp3Bytes > 1000)
        for (uri in listOf(result.mp4, result.mp3)) {
            context.contentResolver.query(uri, arrayOf(MediaStore.MediaColumns.IS_PENDING), null, null, null)!!.use { cursor ->
                assertTrue(cursor.moveToFirst())
                assertEquals(0, cursor.getInt(0))
            }
        }
    }
}
