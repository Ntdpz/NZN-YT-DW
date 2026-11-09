package th.ntdpz.ytdw.prototype

import android.app.NotificationManager
import android.content.Intent
import android.provider.MediaStore
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import th.ntdpz.ytdw.core.*
import th.ntdpz.ytdw.prototype.background.DownloadService
import th.ntdpz.ytdw.prototype.queue.QueueStore
import java.util.concurrent.TimeUnit

@RunWith(AndroidJUnit4::class)
class QueueServiceInstrumentedTest {
    private val instrumentation = InstrumentationRegistry.getInstrumentation()
    private val context = instrumentation.targetContext
    private fun waitUntil(seconds: Long, condition: () -> Boolean) {
        val deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(seconds)
        while (!condition() && System.nanoTime() < deadline) Thread.sleep(100)
        assertTrue("condition timed out after $seconds seconds", condition())
    }
    private fun foreground() {
        if (android.os.Build.VERSION.SDK_INT >= 33)
            instrumentation.uiAutomation.grantRuntimePermission(context.packageName, android.Manifest.permission.POST_NOTIFICATIONS)
        instrumentation.startActivitySync(Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        instrumentation.waitForIdleSync()
    }
    @Test fun realQueueCompletesMp4AndMp3WithScreenOffAndSingleActiveSlot() = runBlocking<Unit> {
        foreground()
        val store = QueueStore.get(context)
        check(store.snapshot().none { it.state == State.QUEUED || it.state in activeStates }) {
            "test must not start pre-existing pending user jobs"
        }
        val url = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
        store.add(Request(url, Format.MP4, Quality.P360))
        val a = store.snapshot().last().id
        store.add(Request(url, Format.MP3, audioQuality = AudioQuality.K128))
        val b = store.snapshot().last().id
        DownloadService.start(context)
        try {
            waitUntil(45) { store.jobs.value.any { it.id == a && it.state == State.RUNNING } }
            waitUntil(10) { context.getSystemService(NotificationManager::class.java).activeNotifications.any {
                it.notification.actions?.any { action -> action.title == "ยกเลิกงาน" } == true
            } }
            val notices = context.getSystemService(NotificationManager::class.java).activeNotifications
            assertTrue(notices.any { it.notification.actions?.any { action -> action.title == "ยกเลิกงาน" } == true })
            instrumentation.uiAutomation.executeShellCommand("input keyevent KEYCODE_SLEEP").close()
            var overlap = false
            waitUntil(180) {
                val jobs = store.jobs.value
                if (jobs.count { it.state in activeStates } > 1) overlap = true
                jobs.filter { it.id == a || it.id == b }.all { it.state in terminalStates }
            }
            assertFalse("more than one active slot", overlap)
            for (id in listOf(a, b)) {
                val job = store.snapshot().first { it.id == id }
                assertEquals(job.error, State.SUCCESS, job.state)
                context.contentResolver.query(android.net.Uri.parse(job.resultUri), arrayOf(MediaStore.Downloads.IS_PENDING, MediaStore.Downloads.SIZE), null, null, null)!!.use {
                    assertTrue(it.moveToFirst()); assertEquals(0, it.getInt(0)); assertTrue(it.getLong(1) > 0)
                }
            }
            waitUntil(10) { !DownloadService.busy.value }
        } finally {
            instrumentation.uiAutomation.executeShellCommand("input keyevent KEYCODE_WAKEUP").close()
        }
    }

    @Test fun notificationCancelPersistsCancelledJobAndRetry() = runBlocking<Unit> {
        foreground()
        val store = QueueStore.get(context)
        check(store.snapshot().none { it.state == State.QUEUED || it.state in activeStates })
        store.add(Request("https://www.youtube.com/watch?v=jNQXAC9IVRw", Format.MP4, Quality.P720))
        val id = store.snapshot().last().id
        DownloadService.start(context)
        waitUntil(45) { store.jobs.value.any { it.id == id && it.state == State.RUNNING } }
        waitUntil(10) { context.getSystemService(NotificationManager::class.java).activeNotifications.any {
            it.notification.actions?.any { action -> action.title == "ยกเลิกงาน" } == true
        } }
        val notification = context.getSystemService(NotificationManager::class.java).activeNotifications
            .first { it.notification.actions?.any { action -> action.title == "ยกเลิกงาน" } == true }.notification
        notification.actions.first { it.title == "ยกเลิกงาน" }.actionIntent.send()
        waitUntil(30) { store.jobs.value.any { it.id == id && it.state == State.CANCELLED } }
        waitUntil(10) { !DownloadService.busy.value }
        assertNull(store.snapshot().first { it.id == id }.resultUri)
        store.retry(id)
        assertEquals(State.QUEUED, store.snapshot().first { it.id == id }.state)
        store.cancel(id) // Leave only this test's job inactive; retain history and completed files.
    }
}
