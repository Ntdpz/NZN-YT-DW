package th.ntdpz.ytdw.prototype.queue

import android.content.Context
import android.util.AtomicFile
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import org.json.JSONArray
import org.json.JSONObject
import th.ntdpz.ytdw.core.*
import java.io.File

/** Serialized owner of the app's queue. A failed atomic write leaves the in-memory queue unchanged. */
class QueueStore(context: Context) {
    companion object {
        @Volatile private var shared: QueueStore? = null
        fun get(context: Context): QueueStore = shared ?: synchronized(this) {
            shared ?: QueueStore(context.applicationContext).also { shared = it }
        }
    }
    private val file = AtomicFile(File(context.filesDir, "download-queue-v1.json"))
    private val mutex = Mutex()
    private var queue: Queue? = null
    private val published = MutableStateFlow<List<Job>>(emptyList())
    val jobs = published.asStateFlow()

    suspend fun snapshot(): List<Job> = mutex.withLock { current().snapshot().also { published.value = it } }
    suspend fun add(request: Request): Pair<List<Job>, Boolean> = mutate { it.add(request) != null }
    suspend fun cancel(id: String): List<Job> = mutate { it.cancel(id); true }.first
    suspend fun retry(id: String): List<Job> = mutate { it.retry(id); true }.first
    suspend fun resume() { mutate { it.resume(); true } }
    suspend fun pause() { mutate { it.pause(); true } }
    suspend fun beginNext(): Job? {
        var selected: Job? = null
        mutate { q -> selected = q.next(); selected?.let { q.start(it.id) }; selected != null }
        return selected
    }
    suspend fun processing(id: String) { mutate { it.processing(id); true } }
    suspend fun saving(id: String) { mutate { it.saving(id); true } }
    suspend fun success(id: String, uri: String) { mutate { it.success(id, uri); true } }
    suspend fun failed(id: String, message: String) { mutate { it.failed(id, message); true } }
    suspend fun cancelled(id: String) { mutate { it.cancelled(id); true } }

    private fun current(): Queue {
        queue?.let { return it }
        val base = file.baseFile
        if (!base.exists() && !File(base.path + ".bak").exists()) return Queue().also { queue = it }
        require(base.length() <= 32_000_000L) { "ไฟล์คิวใหญ่ผิดปกติ" }
        val json = JSONObject(file.readFully().toString(Charsets.UTF_8))
        require(json.getInt("schema") == 1) { "รูปแบบคิวที่เก็บไว้ไม่รองรับ" }
        val jobs = json.getJSONArray("jobs")
        require(jobs.length() <= 500) { "คิวที่เก็บไว้เกินกำหนด" }
        val restored = (0 until jobs.length()).map { index ->
            val item = jobs.getJSONObject(index)
            val input = item.getJSONObject("request")
            Job(
                id = item.getString("id"),
                request = Request(input.getString("url"), Format.valueOf(input.getString("format")),
                    Quality.valueOf(input.getString("quality")), input.getString("destination"),
                    AudioQuality.valueOf(input.optString("audioQuality", "BEST"))),
                state = State.valueOf(item.getString("state")),
                progress = item.getInt("progress"),
                resultUri = item.optString("resultUri").takeIf { it.isNotEmpty() },
                error = item.optString("error"))
        }
        require(restored.map { it.id }.toSet().size == restored.size) { "รหัสงานในคิวซ้ำ" }
        return Queue(restored).also { queue = it }
    }

    private suspend fun mutate(change: (Queue) -> Boolean): Pair<List<Job>, Boolean> = mutex.withLock {
        val old = current()
        val candidate = old.copyForTransaction()
        val changed = change(candidate)
        if (changed) {
            val root = JSONObject().put("schema", 1).put("jobs", JSONArray().also { list ->
                candidate.snapshot().forEach { job ->
                    list.put(JSONObject().put("id", job.id).put("state", job.state.name)
                        .put("progress", job.progress).put("resultUri", job.resultUri ?: "")
                        .put("error", job.error)
                        .put("request", JSONObject().put("url", job.request.url)
                            .put("format", job.request.format.name).put("quality", job.request.quality.name)
                            .put("destination", job.request.destination)
                            .put("audioQuality", job.request.audioQuality.name)))
                }
            })
            var output: java.io.FileOutputStream? = null
            try {
                output = file.startWrite()
                val bytes = root.toString().toByteArray(Charsets.UTF_8)
                require(bytes.size <= 32_000_000) { "ไฟล์คิวใหญ่เกินกำหนด" }
                output.write(bytes)
                file.finishWrite(output)
            } catch (failure: Exception) {
                if (output != null) file.failWrite(output)
                throw failure
            }
            queue = candidate
            published.value = candidate.snapshot()
        }
        candidate.snapshot() to changed
    }
}
