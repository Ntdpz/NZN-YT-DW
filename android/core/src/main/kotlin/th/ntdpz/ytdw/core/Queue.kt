package th.ntdpz.ytdw.core

import java.net.URI
import java.util.UUID

enum class Format { MP4, MP3 }
enum class Quality(val height: Int?) { BEST(null), P2160(2160), P1440(1440), P1080(1080), P720(720), P480(480), P360(360) }
enum class AudioQuality(val bitrateKbps: Int?) { BEST(null), K192(192), K128(128) }
enum class State { QUEUED, RUNNING, PROCESSING, SAVING, CANCELLING, SUCCESS, ERROR, CANCELLED }
val activeStates = setOf(State.RUNNING, State.PROCESSING, State.SAVING, State.CANCELLING)
val terminalStates = setOf(State.SUCCESS, State.ERROR, State.CANCELLED)

/** Initial input gate only. This does NOT defend CDN, redirects, DNS or native protocols. */
object YouTubeInput {
    fun validate(input: String): String {
        require(input.none { it.code < 32 || it.code == 127 }) { "ลิงก์มีอักขระที่ไม่อนุญาต" }
        val value = input.trim()
        require(value.length in 1..8192 && value.none { it.isWhitespace() }) { "วางลิงก์หนึ่งลิงก์" }
        val uri = URI(value)
        require(uri.scheme == "https" && uri.rawUserInfo == null && uri.port in listOf(-1, 443)) { "ใช้ลิงก์ HTTPS ของ YouTube" }
        require(uri.host?.lowercase() in setOf("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be")) { "ต้นแบบรับเฉพาะลิงก์ YouTube" }
        require(uri.rawFragment == null) { "ลิงก์ไม่ควรมี fragment" }
        resourceKey(value) // Reject collections / malformed IDs in the first version.
        return value
    }
    fun resourceKey(value: String): String {
        val uri = URI(value)
        val id = if (uri.host?.lowercase() == "youtu.be") uri.path.removePrefix("/") else {
            if (uri.path == "/watch") {
                val entries = uri.rawQuery.orEmpty().split("&").filter { it.substringBefore("=") == "v" }
                require(entries.size == 1) { "ต้องมีรหัสคลิปหนึ่งรายการ" }
                entries.single().substringAfter("=", "")
            } else {
                require(uri.path.startsWith("/shorts/") || uri.path.startsWith("/embed/") || uri.path.startsWith("/live/")) { "ยังไม่รองรับ playlist หรือช่อง" }
                uri.path.substringAfter('/', "").substringAfter('/', "")
            }
        }
        require(Regex("[A-Za-z0-9_-]{11}").matches(id)) { "รหัสคลิปไม่ถูกต้อง" }
        return "youtube:$id"
    }
}

data class Request(val url: String, val format: Format = Format.MP3, val quality: Quality = Quality.BEST,
                   val destination: String = "downloads", val audioQuality: AudioQuality = AudioQuality.BEST) {
    init { YouTubeInput.validate(url); require(destination == "downloads" || destination.startsWith("content://")) }
    fun signature() = listOf(YouTubeInput.resourceKey(url), format.name,
        if (format == Format.MP4) quality.name else audioQuality.name, destination)
}
data class Job(val id: String = UUID.randomUUID().toString(), val request: Request, val state: State = State.QUEUED,
               val progress: Int = 0, val resultUri: String? = null, val error: String = "")

/** Platform independent rules. Owner serializes access; persistence must succeed before scheduling. */
class Queue private constructor(restored: List<Job>, recoverActive: Boolean, initiallyPaused: Boolean?) {
    constructor(restored: List<Job> = emptyList()) : this(restored, true, null)
    private val items = restored.take(500).map {
        if (recoverActive && it.state in activeStates) it.copy(state = State.QUEUED, progress = 0, resultUri = null) else it
    }.toMutableList()
    var paused: Boolean = initiallyPaused ?: items.any { it.state == State.QUEUED }
        private set
    fun snapshot(): List<Job> = items.toList()
    /** Transaction copy within a live owner; recovery applies only when loading from disk. */
    fun copyForTransaction(): Queue = Queue(snapshot(), false, paused)
    fun pause() { paused = true }
    fun resume() { paused = false }
    fun add(request: Request): Job? {
        if (items.any { it.state !in terminalStates && it.request.signature() == request.signature() }) return null
        require(items.size < 500) { "คิวเต็ม 500 งาน" }
        return Job(request = request).also { items.add(it) }
    }
    fun next(): Job? = if (paused || items.any { it.state in activeStates }) null else items.firstOrNull { it.state == State.QUEUED }
    fun start(id: String) {
        require(next()?.id == id) { "เริ่มได้ครั้งละหนึ่งงานตามลำดับคิว" }
        update(id) { it.copy(state = State.RUNNING, error = "") }
    }
    fun processing(id: String) = update(id) { require(it.state == State.RUNNING); it.copy(state = State.PROCESSING) }
    fun saving(id: String) = update(id) { require(it.state == State.PROCESSING); it.copy(state = State.SAVING) }
    fun success(id: String, uri: String) = update(id) {
        // A cancel arriving after the storage commit must not hide an already completed file.
        require(it.state in setOf(State.SAVING, State.CANCELLING) && uri.startsWith("content://")); it.copy(state = State.SUCCESS, progress = 100, resultUri = uri)
    }
    fun failed(id: String, message: String) = update(id) {
        require(it.state in activeStates && it.state != State.CANCELLING); it.copy(state = State.ERROR, error = message)
    }
    fun cancel(id: String) = update(id) {
        when (it.state) {
            State.QUEUED -> it.copy(state = State.CANCELLED)
            in activeStates -> it.copy(state = State.CANCELLING)
            else -> it
        }
    }
    /** Only after the process group and storage writer are confirmed stopped. */
    fun cancelled(id: String) = update(id) { require(it.state == State.CANCELLING); it.copy(state = State.CANCELLED) }
    fun retry(id: String) = update(id) {
        require(it.state == State.ERROR || it.state == State.CANCELLED)
        require(items.none { other -> other.id != id && other.state !in terminalStates && other.request.signature() == it.request.signature() })
        it.copy(state = State.QUEUED, progress = 0, resultUri = null, error = "")
    }
    private fun update(id: String, change: (Job) -> Job) {
        val index = items.indexOfFirst { it.id == id }
        require(index >= 0) { "ไม่พบงาน" }
        items[index] = change(items[index])
    }
}
