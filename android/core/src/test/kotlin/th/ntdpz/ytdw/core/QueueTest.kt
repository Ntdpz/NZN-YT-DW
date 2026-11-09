package th.ntdpz.ytdw.core

import org.junit.Assert.*
import org.junit.Test

class QueueTest {
    private val url = "https://www.youtube.com/watch?v=BaW_jenozKc"
    @Test fun cancellationAfterStorageCommitKeepsCompletedUri() {
        val queue = Queue()
        val job = queue.add(Request(url))!!
        queue.start(job.id); queue.processing(job.id); queue.saving(job.id)
        queue.cancel(job.id)
        queue.success(job.id, "content://downloads/committed")
        assertEquals(State.SUCCESS, queue.snapshot().single().state)
        assertEquals("content://downloads/committed", queue.snapshot().single().resultUri)
    }
    @Test fun transactionCopyDoesNotRecoverLiveActiveWorkOrReleaseItsSlot() {
        val original = Queue()
        val a = original.add(Request(url))!!
        original.start(a.id)
        val copy = original.copyForTransaction()
        copy.add(Request(url, Format.MP4))
        assertEquals(State.RUNNING, copy.snapshot().first().state)
        assertNull(copy.next())
        assertEquals(1, original.snapshot().size)
        copy.cancel(a.id)
        val cancelling = copy.copyForTransaction()
        assertEquals(State.CANCELLING, cancelling.snapshot().first().state)
        assertNull(cancelling.next())
        cancelling.cancelled(a.id)
        assertNotNull(cancelling.next())
        copy.pause()
        assertTrue(copy.copyForTransaction().paused)
    }
    @Test fun aliasesDeduplicateButDifferentFormatsQueue() {
        val q = Queue()
        val a = q.add(Request(url))!!
        assertNull(q.add(Request("https://youtu.be/BaW_jenozKc")))
        val b = q.add(Request(url, Format.MP4))!!
        q.start(a.id)
        assertNull(q.next())
        q.cancel(a.id)
        assertNull(q.next())
        q.cancelled(a.id)
        assertEquals(b, q.next())
    }
    @Test fun restoredActiveWorkRequiresExplicitResume() {
        for (state in activeStates) {
            val q = Queue(listOf(Job(request = Request(url), state = state, progress = 74),
                Job(request = Request(url, Format.MP4), state = State.SUCCESS, resultUri = "content://result")))
            assertTrue(q.paused); assertNull(q.next())
            assertEquals(State.SUCCESS, q.snapshot()[1].state)
            q.resume(); assertEquals(0, q.next()!!.progress)
        }
    }
    @Test fun successRequiresStorageCommitAndRetryPreservesDestination() {
        val q = Queue(); val a = q.add(Request(url, destination = "content://tree/user"))!!
        q.start(a.id)
        assertThrows(IllegalArgumentException::class.java) { q.success(a.id, "content://result") }
        q.failed(a.id, "พื้นที่ไม่พอ"); q.retry(a.id)
        assertEquals(a.request, q.next()!!.request)
        q.start(a.id); q.processing(a.id); q.saving(a.id); q.success(a.id, "content://result")
        assertEquals(State.SUCCESS, q.snapshot().single().state)
    }
    @Test fun retryCannotCreateAnActiveDuplicate() {
        val q = Queue(); val a = q.add(Request(url))!!
        q.cancel(a.id); q.add(Request(url))
        assertThrows(IllegalArgumentException::class.java) { q.retry(a.id) }
    }
    @Test fun boundsAndPause() {
        val q = Queue(); repeat(500) { q.add(Request(url, destination = "content://tree/$it")) }
        assertThrows(IllegalArgumentException::class.java) { q.add(Request(url, destination = "content://tree/501")) }
        q.pause(); assertNull(q.next()); q.resume(); assertNotNull(q.next())
    }
    @Test fun unsafeInitialUrlsAreRejected() {
        for (value in listOf("http://youtu.be/BaW_jenozKc", "https://localhost/watch?v=BaW_jenozKc",
            "https://youtube.com.evil.test/watch?v=BaW_jenozKc", "https://user@youtube.com/watch?v=BaW_jenozKc",
            "https://youtube.com:444/watch?v=BaW_jenozKc", "https://youtube.com/watch?v=BaW_jenozKc\u0000",
            "https://youtube.com/watch?v=BaW_jenozKc&v=BaW_jenozKc", "https://youtu.be/../../secret",
            "https://youtube.com/playlist?list=abc")) {
            assertThrows(Exception::class.java) { YouTubeInput.validate(value) }
        }
    }
    @Test fun formatSpecificQualityControlsDeduplication() {
        val q = Queue()
        assertNotNull(q.add(Request(url, Format.MP3, Quality.BEST, audioQuality = AudioQuality.K192)))
        assertNull(q.add(Request(url, Format.MP3, Quality.P1080, audioQuality = AudioQuality.K192)))
        assertNotNull(q.add(Request(url, Format.MP3, audioQuality = AudioQuality.K128)))
        assertNotNull(q.add(Request(url, Format.MP4, Quality.P720)))
        assertNotNull(q.add(Request(url, Format.MP4, Quality.P1080)))
    }
}
