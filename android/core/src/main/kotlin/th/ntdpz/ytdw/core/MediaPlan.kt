package th.ntdpz.ytdw.core

/** yt-dlp JSON is untrusted metadata. Only single direct HTTPS media URLs enter this planner. */
data class StreamFormat(
    val id: String,
    val url: String,
    val protocol: String,
    val container: String,
    val videoCodec: String,
    val audioCodec: String,
    val height: Int?,
    val bitrateKbps: Double?,
    val fragments: Boolean = false,
)

data class MediaPlan(val video: StreamFormat?, val audio: StreamFormat, val merge: Boolean)

object MediaPlanner {
    private fun direct(item: StreamFormat): Boolean =
        item.protocol == "https" && !item.fragments && item.id.length in 1..80 &&
            item.id.none { it.code < 32 } && item.url.length in 1..16_384 &&
            item.url.startsWith("https://")

    fun select(request: Request, formats: List<StreamFormat>): MediaPlan {
        require(formats.size <= 500) { "รายการรูปแบบมากเกินไป" }
        val candidates = formats.filter(::direct)
        val audio = candidates.filter { it.audioCodec != "none" && it.videoCodec == "none" }
        if (request.format == Format.MP3) {
            val selected = audio.maxWithOrNull(compareBy<StreamFormat> { it.bitrateKbps ?: 0.0 }
                .thenBy { if (it.container == "m4a") 1 else 0 }) ?: error("ไม่มีเสียงแบบ HTTPS ที่รองรับ")
            return MediaPlan(null, selected, false)
        }
        val cap = request.quality.height ?: Int.MAX_VALUE
        val video = candidates.filter {
            it.videoCodec.startsWith("avc1") && it.audioCodec == "none" &&
                it.container == "mp4" && (it.height ?: 0) in 1..cap
        }.maxWithOrNull(compareBy<StreamFormat> { it.height ?: 0 }.thenBy { it.bitrateKbps ?: 0.0 })
        val m4a = audio.filter { it.container == "m4a" && it.audioCodec.startsWith("mp4a") }
            .maxByOrNull { it.bitrateKbps ?: 0.0 }
        if (video != null && m4a != null) return MediaPlan(video, m4a, true)
        val combined = candidates.filter {
            it.container == "mp4" && it.videoCodec.startsWith("avc1") &&
                it.audioCodec.startsWith("mp4a") && (it.height ?: 0) in 1..cap
        }.maxWithOrNull(compareBy<StreamFormat> { it.height ?: 0 }.thenBy { it.bitrateKbps ?: 0.0 })
            ?: error("ไม่มี MP4 ภาพและเสียงที่ตรงคุณภาพ")
        return MediaPlan(null, combined, false)
    }
}
