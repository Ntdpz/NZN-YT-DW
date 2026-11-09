package th.ntdpz.ytdw.prototype.background

import android.app.*
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.IBinder
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import th.ntdpz.ytdw.core.State
import th.ntdpz.ytdw.core.activeStates
import th.ntdpz.ytdw.prototype.MainActivity
import th.ntdpz.ytdw.prototype.engine.DownloadJobEngine
import th.ntdpz.ytdw.prototype.engine.OfflineProbe
import th.ntdpz.ytdw.prototype.queue.QueueStore

/** User-started foreground owner. No boot receiver, automatic resume or sticky restart. */
class DownloadService : Service() {
    companion object {
        private const val CHANNEL = "downloads"
        private const val NOTIFICATION = 10
        private const val START = "th.ntdpz.ytdw.START_QUEUE"
        private const val CANCEL = "th.ntdpz.ytdw.CANCEL_JOB"
        private val occupied = MutableStateFlow(false)
        val busy = occupied.asStateFlow()
        private val status = MutableStateFlow("")
        val message = status.asStateFlow()
        @Volatile var blockedUntilRestart = false; private set
        fun start(context: Context) {
            check(!blockedUntilRestart) { "เครื่องมือหยุดผิดปกติ กรุณาปิดแอปแล้วเปิดใหม่" }
            context.startForegroundService(Intent(context, DownloadService::class.java).setAction(START))
        }
        fun cancel(context: Context, id: String) {
            context.startService(Intent(context, DownloadService::class.java).setAction(CANCEL).putExtra("id", id))
        }
    }
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private lateinit var store: QueueStore
    @Volatile private var engine: DownloadJobEngine? = null
    @Volatile private var preparation: OfflineProbe? = null
    @Volatile private var activeId: String? = null
    @Volatile private var stopRequested = false
    private var running = false

    override fun onCreate() {
        super.onCreate()
        store = QueueStore.get(this)
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel(CHANNEL, "ดาวน์โหลด", NotificationManager.IMPORTANCE_LOW))
    }
    override fun onBind(intent: Intent?): IBinder? = null
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == START) {
            if (running || blockedUntilRestart) return START_NOT_STICKY
            startForeground(NOTIFICATION, notification("กำลังเตรียมเครื่องมือ", null), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
            running = true; occupied.value = true; stopRequested = false
            scope.launch { runQueue() }
        } else if (intent?.action == CANCEL) {
            val id = intent.getStringExtra("id")
            scope.launch {
                try {
                    if (id == null) {
                        stopRequested = true
                        store.pause()
                        preparation?.cancel()
                    } else {
                        val job = store.snapshot().find { it.id == id }
                        if (job != null && (job.state == State.QUEUED || job.state in activeStates)) {
                            store.cancel(id) // Persist intent before signalling the active engine.
                            if (activeId == id) engine?.cancel()
                        }
                    }
                } catch (_: Exception) { stopRequested = true; engine?.cancel(); preparation?.cancel() }
            }
            if (!running) stopSelf(startId)
        } else if (!running) stopSelf(startId)
        return START_NOT_STICKY
    }

    private suspend fun runQueue() {
        try {
            store.resume()
            val tools = OfflineProbe(this).also { preparation = it }
            update("กำลังตรวจเครื่องมือ", null)
            tools.execute { }
            preparation = null
            while (!stopRequested) {
                val job = store.beginNext() ?: break
                activeId = job.id
                val worker = DownloadJobEngine(this).also { engine = it }
                if (store.snapshot().first { it.id == job.id }.state == State.CANCELLING) worker.cancel()
                update("กำลังดาวน์โหลด ${job.request.format}", job.id)
                try {
                    val result = worker.execute(job.request) { phase ->
                        when (phase) {
                            State.PROCESSING -> store.processing(job.id)
                            State.SAVING -> store.saving(job.id)
                            else -> error("invalid engine phase")
                        }
                        update(if (phase == State.SAVING) "กำลังบันทึกไฟล์" else "กำลังรวมภาพและเสียง / แปลงไฟล์", job.id)
                    }
                    store.success(job.id, result.toString())
                    status.value = "บันทึก ${job.request.format} ลง Download/YT-DW แล้ว"
                } catch (failure: Exception) {
                    if (failure is CancellationException) throw failure
                    val message = failure.message.orEmpty().take(700)
                    status.value = message.ifBlank { "ดาวน์โหลดไม่สำเร็จ" }
                    if (message.contains("เครื่องมือไม่หยุด") || message.contains("หยุด process ของเครื่องมือไม่สำเร็จ")) {
                        blockedUntilRestart = true; stopRequested = true; store.pause()
                        // Leave the active slot occupied until a new app process restores it paused.
                    } else {
                        val state = store.snapshot().first { it.id == job.id }.state
                        if (state == State.CANCELLING) store.cancelled(job.id)
                        else store.failed(job.id, message.ifBlank { "ดาวน์โหลดไม่สำเร็จ" })
                    }
                } finally { engine = null; activeId = null }
            }
        } catch (failure: Exception) {
            stopRequested = true
            status.value = failure.message ?: "เริ่มคิวไม่สำเร็จ"
            if (failure !is CancellationException) store.pause()
        } finally {
            preparation = null
            withContext(NonCancellable + Dispatchers.Main.immediate) {
                // Keep busy until onDestroy: an old stopSelf must not destroy a newly started loop.
                stopForeground(STOP_FOREGROUND_REMOVE)
                stopSelf()
            }
        }
    }

    private fun notification(text: String, id: String?): Notification {
        val open = PendingIntent.getActivity(this, 1, Intent(this, MainActivity::class.java), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val cancel = PendingIntent.getService(this, 2, Intent(this, DownloadService::class.java).setAction(CANCEL)
            .apply { if (id != null) putExtra("id", id) }, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        return Notification.Builder(this, CHANNEL).setSmallIcon(android.R.drawable.stat_sys_download)
            .setContentTitle("YT-DW").setContentText(text).setContentIntent(open).setOngoing(true)
            .addAction(Notification.Action.Builder(null, if (id == null) "หยุดคิว" else "ยกเลิกงาน", cancel).build()).build()
    }
    private fun update(text: String, id: String?) {
        getSystemService(NotificationManager::class.java).notify(NOTIFICATION, notification(text, id))
    }
    override fun onDestroy() {
        stopRequested = true; preparation?.cancel(); engine?.cancel()
        running = false; scope.cancel(); occupied.value = false
        super.onDestroy()
    }
}
