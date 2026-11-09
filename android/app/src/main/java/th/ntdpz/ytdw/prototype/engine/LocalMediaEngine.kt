package th.ntdpz.ytdw.prototype.engine

import com.arthenica.ffmpegkit.*
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/** Local argument-array JNI adapter. No shell, remote input, updater or global cancel. */
class LocalMediaEngine {
    private val cancelled = AtomicBoolean(false)
    @Volatile private var active: Session? = null
    fun cancel() { cancelled.set(true); active?.let { FFmpegKit.cancel(it.sessionId) } }
    fun run(args: List<String>, probe: Boolean = false, cancelAfterMs: Long? = null): String {
        check(!cancelled.get()) { "ยกเลิกการตรวจแล้ว" }
        val completed = CountDownLatch(1)
        val output = StringBuilder()
        val callback = LogCallback { entry -> synchronized(output) {
            output.append(entry.message)
            if (output.length > 32768) output.delete(0, output.length - 32768)
        } }
        val session: Session = if (probe) FFprobeSession.create(args.toTypedArray(), { completed.countDown() }, callback)
            else FFmpegSession.create(args.toTypedArray(), { completed.countDown() }, callback, null)
        active = session
        try {
            check(!cancelled.get()) { "ยกเลิกการตรวจแล้ว" }
            if (probe) FFmpegKitConfig.asyncFFprobeExecute(session as FFprobeSession)
            else FFmpegKitConfig.asyncFFmpegExecute(session as FFmpegSession)
            if (cancelled.get()) FFmpegKit.cancel(session.sessionId)
            if (cancelAfterMs != null) {
                check(!completed.await(cancelAfterMs, TimeUnit.MILLISECONDS)) { "งานทดสอบจบก่อนส่งคำสั่งยกเลิก" }
                FFmpegKit.cancel(session.sessionId)
            }
            if (!completed.await(60, TimeUnit.SECONDS)) {
                FFmpegKit.cancel(session.sessionId)
                check(completed.await(10, TimeUnit.SECONDS)) { "เครื่องมือไม่หยุดหลังหมดเวลา ต้องหยุดต้นแบบ" }
                error("เครื่องมือใช้เวลาเกิน 60 วินาที")
            }
            check(!cancelled.get()) { "ยกเลิกการตรวจแล้ว" }
            // Native completion can precede the final Java log callbacks (including ffprobe JSON).
            val text = session.getAllLogsAsString(5000).takeLast(32768)
            if (cancelAfterMs != null) check(ReturnCode.isCancel(session.returnCode)) { "ผลยกเลิกไม่ตรง: ${session.returnCode}" }
            else check(ReturnCode.isSuccess(session.returnCode)) { "FFmpegKit ${session.returnCode}: ${text.takeLast(1200)} ${session.failStackTrace ?: ""}" }
            return text
        } finally { active = null }
    }
}
