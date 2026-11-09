package th.ntdpz.ytdw.core

import org.junit.Assert.*
import org.junit.Test

class MediaPlannerTest {
    private fun f(id: String, ext: String, v: String, a: String, height: Int?, rate: Double,
                  protocol: String = "https", fragments: Boolean = false) =
        StreamFormat(id, "https://cdn.example/$id", protocol, ext, v, a, height, rate, fragments)
    private val url = "https://youtu.be/BaW_jenozKc"

    @Test fun mp4PrefersHighestAllowedSeparateAvcAndAac() {
        val formats = listOf(
            f("v360", "mp4", "avc1.42001e", "none", 360, 500.0),
            f("v1080", "mp4", "avc1.640028", "none", 1080, 2000.0),
            f("v720", "mp4", "avc1.4d401f", "none", 720, 1500.0),
            f("opus", "webm", "none", "opus", null, 160.0),
            f("aac", "m4a", "none", "mp4a.40.2", null, 128.0),
        )
        val plan = MediaPlanner.select(Request(url, Format.MP4, Quality.P720), formats)
        assertEquals("v720", plan.video?.id)
        assertEquals("aac", plan.audio.id)
        assertTrue(plan.merge)
    }

    @Test fun rejectsManifestFragmentsAndUsesCombinedFallback() {
        val formats = listOf(
            f("dash", "mp4", "avc1.4d401f", "none", 720, 1000.0, "m3u8_native"),
            f("frag", "mp4", "avc1.4d401f", "none", 720, 1000.0, fragments = true),
            f("combined", "mp4", "avc1.4d401f", "mp4a.40.2", 480, 700.0),
        )
        val plan = MediaPlanner.select(Request(url, Format.MP4, Quality.P720), formats)
        assertNull(plan.video)
        assertEquals("combined", plan.audio.id)
        assertFalse(plan.merge)
        assertThrows(IllegalStateException::class.java) {
            MediaPlanner.select(Request(url, Format.MP4, Quality.P360), formats)
        }
    }

    @Test fun mp3SelectsBestDirectAudioAndRejectsUnavailable() {
        val formats = listOf(
            f("aac", "m4a", "none", "mp4a.40.2", null, 128.0),
            f("opus", "webm", "none", "opus", null, 160.0),
            f("http", "m4a", "none", "mp4a.40.2", null, 192.0, "http"),
        )
        assertEquals("opus", MediaPlanner.select(Request(url, Format.MP3), formats).audio.id)
        assertThrows(IllegalStateException::class.java) {
            MediaPlanner.select(Request(url, Format.MP3), formats.drop(2))
        }
    }
}
