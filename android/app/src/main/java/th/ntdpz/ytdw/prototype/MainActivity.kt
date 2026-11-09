package th.ntdpz.ytdw.prototype

import android.app.Application
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.*
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import th.ntdpz.ytdw.core.AudioQuality
import th.ntdpz.ytdw.core.Format
import th.ntdpz.ytdw.core.Job
import th.ntdpz.ytdw.core.Quality
import th.ntdpz.ytdw.core.Request
import th.ntdpz.ytdw.core.YouTubeInput
import th.ntdpz.ytdw.prototype.engine.OfflineProbe
import th.ntdpz.ytdw.prototype.engine.SampleDownloadProbe
import th.ntdpz.ytdw.prototype.queue.QueueStore
import th.ntdpz.ytdw.prototype.storage.DownloadsWriter
import th.ntdpz.ytdw.prototype.background.DownloadService
import java.io.File
import java.util.UUID

/* Hallmark · pre-emit critique: P4 H4 E4 S5 R5 V4; native Thai utility, Hum palette retained. */
class HomeModel(app: Application) : AndroidViewModel(app) {
    private val store = QueueStore.get(app)
    var jobs by mutableStateOf<List<Job>>(emptyList()); private set
    var loaded by mutableStateOf(false); private set
    var message by mutableStateOf(""); private set
    var messageIsError by mutableStateOf(false); private set
    fun clearMessage() { message = ""; messageIsError = false }
    init {
        viewModelScope.launch {
            try {
                jobs = withContext(Dispatchers.IO) { store.snapshot() }; loaded = true
                store.jobs.collect { jobs = it }
            }
            catch (failure: Exception) { messageIsError = true; message = "เปิดคิวไม่สำเร็จ: ${failure.message ?: "ข้อมูลคิวมีปัญหา"}" }
        }
    }
    fun add(url: String, format: Format, quality: Quality, audioQuality: AudioQuality, onAdded: () -> Unit) {
        if (!loaded) return
        val request = try { Request(YouTubeInput.validate(url), format, quality, audioQuality = audioQuality) }
            catch (failure: Exception) { messageIsError = true; message = failure.message ?: "ลิงก์ไม่ถูกต้อง"; return }
        viewModelScope.launch {
            try {
                val (_, added) = withContext(Dispatchers.IO) { store.add(request) }
                messageIsError = !added
                message = if (added) "เพิ่มในคิวแล้ว" else "ลิงก์และตัวเลือกนี้อยู่ในคิวแล้ว"
                if (added) onAdded()
            } catch (failure: Exception) { messageIsError = true; message = "บันทึกคิวไม่สำเร็จ: ${failure.message ?: "ลองใหม่อีกครั้ง"}" }
        }
    }
    fun cancel(id: String) {
        if (DownloadService.busy.value) {
            DownloadService.cancel(getApplication(), id)
        } else edit { store.cancel(id) }
    }
    fun startQueue() {
        try { DownloadService.start(getApplication()) }
        catch (failure: Exception) { messageIsError = true; message = failure.message ?: "เริ่มดาวน์โหลดไม่สำเร็จ" }
    }
    fun retry(id: String) = edit { store.retry(id) }
    fun shareError(text: String, error: Boolean = false) { message = text; messageIsError = error }
    private fun edit(block: suspend () -> List<Job>) {
        if (!loaded) return
        viewModelScope.launch {
            try { withContext(Dispatchers.IO) { block() }; messageIsError = false; message = "บันทึกคิวแล้ว" }
            catch (failure: Exception) { messageIsError = true; message = failure.message ?: "แก้ไขคิวไม่สำเร็จ" }
        }
    }
}

class ProbeModel(app: Application) : AndroidViewModel(app) {
    var lines by mutableStateOf(listOf("ยังไม่ได้ตรวจบนเครื่องนี้")); private set
    var busy by mutableStateOf(false); private set
    var error by mutableStateOf(false); private set
    var done by mutableStateOf(false); private set
    var saveBusy by mutableStateOf(false); private set
    var savedMessage by mutableStateOf(""); private set
    var sampleBusy by mutableStateOf(false); private set
    var sampleMessage by mutableStateOf(""); private set
    var sampleLines by mutableStateOf<List<String>>(emptyList()); private set
    private var probe: OfflineProbe? = null
    private var sample: SampleDownloadProbe? = null
    fun start() {
        if (busy || sampleBusy) return
        busy = true; error = false; done = false; lines = emptyList()
        val active = OfflineProbe(getApplication()).also { probe = it }
        viewModelScope.launch {
            try {
                withContext(Dispatchers.IO) {
                    active.execute { line -> viewModelScope.launch(Dispatchers.Main) { lines = (lines + line).takeLast(40) } }
                }
                done = true
            } catch (failure: Exception) {
                error = true; lines = (lines + (failure.message ?: "ตรวจไม่สำเร็จ")).takeLast(40)
            } finally { busy = false; probe = null }
        }
    }
    fun cancel() { probe?.cancel() }
    fun startSample() {
        if (!done || busy || saveBusy || sampleBusy) return
        sampleBusy = true; sampleMessage = ""; sampleLines = emptyList()
        val active = SampleDownloadProbe(getApplication()).also { sample = it }
        viewModelScope.launch {
            try {
                val result = withContext(Dispatchers.IO) {
                    active.execute { line -> viewModelScope.launch(Dispatchers.Main) {
                        sampleLines = (sampleLines + line).takeLast(12)
                    } }
                }
                sampleMessage = "สำเร็จ: MP4 ${result.mp4Bytes} ไบต์ และ MP3 ${result.mp3Bytes} ไบต์ ใน Download/YT-DW"
            } catch (failure: Exception) {
                sampleMessage = "ทดสอบดาวน์โหลดไม่สำเร็จ: ${failure.message ?: "ลองใหม่อีกครั้ง"}"
            } finally { sampleBusy = false; sample = null }
        }
    }
    fun cancelSample() { sample?.cancel() }
    fun saveTestFiles() {
        if (!done || busy || saveBusy || sampleBusy) return
        saveBusy = true; savedMessage = ""
        viewModelScope.launch {
            try {
                val count = withContext(Dispatchers.IO) {
                    val root = File(getApplication<Application>().noBackupFilesDir, "offline-probe/2026.08.19/synthetic")
                    val writer = DownloadsWriter(getApplication())
                    val unique = UUID.randomUUID().toString().take(8)
                    writer.save(File(root, "merged.mp4"), "yt-dw-test-$unique.mp4", "video/mp4")
                    writer.save(File(root, "converted.mp3"), "yt-dw-test-$unique.mp3", "audio/mpeg")
                    var cancellationChecks = 0
                    try {
                        writer.save(File(root, "merged.mp4"), "yt-dw-cancel-check-$unique.mp4", "video/mp4") {
                            ++cancellationChecks >= 2 // After this call created its own pending URI.
                        }
                        error("การทดสอบยกเลิกการบันทึกไม่ทำงาน")
                    } catch (failure: IllegalStateException) {
                        if (failure.message != "ยกเลิกก่อนเขียนไฟล์") throw failure
                    }
                    2
                }
                savedMessage = "บันทึกไฟล์ทดสอบ $count ไฟล์ และทดสอบยกเลิกไฟล์ค้างผ่าน"
            } catch (failure: Exception) { savedMessage = "บันทึกไม่สำเร็จ: ${failure.message ?: "ลองใหม่อีกครั้ง"}" }
            finally { saveBusy = false }
        }
    }
    override fun onCleared() { probe?.cancel(); sample?.cancel(); super.onCleared() }
}

class MainActivity : ComponentActivity() {
    private var sharedText by mutableStateOf<String?>(null)
    private var shareRevision by mutableIntStateOf(0)
    private fun readShare(intent: Intent?) {
        if (intent?.action == Intent.ACTION_SEND && intent.type == "text/plain") {
            sharedText = intent.getCharSequenceExtra(Intent.EXTRA_TEXT)?.toString()
            shareRevision++
        }
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        readShare(intent)
        setContent {
            th.ntdpz.ytdw.prototype.ui.YtDwTheme {
                th.ntdpz.ytdw.prototype.ui.MobileApp(sharedText, shareRevision)
            }
        }
    }
    override fun onNewIntent(intent: Intent) { super.onNewIntent(intent); setIntent(intent); readShare(intent) }
}
