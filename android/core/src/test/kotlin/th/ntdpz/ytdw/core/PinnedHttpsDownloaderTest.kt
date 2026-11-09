package th.ntdpz.ytdw.core

import java.io.ByteArrayInputStream
import java.io.InputStream
import java.net.InetAddress
import java.nio.file.Files
import org.junit.Assert.*
import org.junit.Test

class PinnedHttpsDownloaderTest {
    private fun ip(value: String) = InetAddress.getByName(value)
    private fun response(status: Int, headers: Map<String, String> = emptyMap(), body: String = "") =
        PinnedHttpsDownloader.Response(status, headers, ByteArrayInputStream(body.toByteArray())) {}

    @Test fun redirectIsCheckedBeforeSecondConnection() {
        val calls = mutableListOf<String>()
        val policy = PublicDestination { host ->
            if (host == "media.example") listOf(ip("8.8.8.8")) else listOf(ip("127.0.0.1"))
        }
        val transport = object : PinnedHttpsDownloader.Transport {
            override fun open(target: PinnedDestination): PinnedHttpsDownloader.Response {
                calls += target.host
                return response(302, mapOf("location" to "https://private.example/file"))
            }
        }
        val output = Files.createTempDirectory("pinned-test").resolve("media.part").toFile()
        try {
            assertThrows(IllegalArgumentException::class.java) {
                PinnedHttpsDownloader(policy, transport).download("https://media.example/start", output, 1024)
            }
            assertEquals(listOf("media.example"), calls)
            assertFalse(output.exists())
        } finally { output.parentFile.delete() }
    }

    @Test fun successFollowsPublicRedirectAndKeepsOriginalFileUntouched() {
        val policy = PublicDestination { listOf(ip("8.8.8.8")) }
        val calls = mutableListOf<String>()
        val transport = object : PinnedHttpsDownloader.Transport {
            override fun open(target: PinnedDestination): PinnedHttpsDownloader.Response {
                calls += target.url.toString()
                return if (calls.size == 1) response(302, mapOf("location" to "/clip"))
                    else response(200, mapOf("content-length" to "4"), "data")
            }
        }
        val dir = Files.createTempDirectory("pinned-test").toFile()
        val output = dir.resolve("media.part")
        try {
            val downloader = PinnedHttpsDownloader(policy, transport)
            assertEquals(4L, downloader.download("https://media.example/start", output, 1024))
            assertEquals("data", output.readText())
            assertEquals(listOf("https://media.example/start", "https://media.example/clip"), calls)
            assertThrows(IllegalArgumentException::class.java) {
                downloader.download("https://media.example/start", output, 1024)
            }
            assertEquals("data", output.readText())
        } finally { output.delete(); dir.delete() }
    }

    @Test fun incompleteOversizedAndCancelledCopiesRemoveOnlyNewPart() {
        val policy = PublicDestination { listOf(ip("8.8.8.8")) }
        val dir = Files.createTempDirectory("pinned-test").toFile()
        try {
            for ((name, body, length, cap) in listOf(
                listOf("short", "data", "5", "10"),
                listOf("large", "data", "4", "3"),
            )) {
                val output = dir.resolve("$name.part")
                val transport = object : PinnedHttpsDownloader.Transport {
                    override fun open(target: PinnedDestination) = response(200, mapOf("content-length" to length), body)
                }
                assertThrows(IllegalStateException::class.java) {
                    PinnedHttpsDownloader(policy, transport).download("https://media.example/clip", output, cap.toLong())
                }
                assertFalse(output.exists())
            }
            val output = dir.resolve("cancel.part")
            val transport = object : PinnedHttpsDownloader.Transport {
                override fun open(target: PinnedDestination) = response(200, body = "data")
            }
            assertThrows(IllegalStateException::class.java) {
                PinnedHttpsDownloader(policy, transport).download("https://media.example/clip", output, 100) { true }
            }
            assertFalse(output.exists())
        } finally { dir.delete() }
    }

    @Test fun contentLengthCompletesWithoutWaitingForServerClose() {
        val policy = PublicDestination { listOf(ip("8.8.8.8")) }
        val body = object : InputStream() {
            private var read = 0
            override fun read(): Int = if (read++ < 4) 'x'.code else error("must not wait for EOF")
        }
        val transport = object : PinnedHttpsDownloader.Transport {
            override fun open(target: PinnedDestination) =
                PinnedHttpsDownloader.Response(200, mapOf("content-length" to "4"), body) {}
        }
        val dir = Files.createTempDirectory("pinned-test").toFile()
        val output = dir.resolve("part")
        try {
            assertEquals(4L, PinnedHttpsDownloader(policy, transport).download("https://media.example/clip", output, 100))
            assertEquals("xxxx", output.readText())
        } finally { output.delete(); dir.delete() }
    }

    @Test fun cancellationAfterFirstChunkRemovesPartialFile() {
        val policy = PublicDestination { listOf(ip("8.8.8.8")) }
        val payload = ByteArray(150_000) { 7 }
        val transport = object : PinnedHttpsDownloader.Transport {
            override fun open(target: PinnedDestination) = PinnedHttpsDownloader.Response(
                200, mapOf("content-length" to payload.size.toString()), ByteArrayInputStream(payload)) {}
        }
        val dir = Files.createTempDirectory("pinned-test").toFile()
        val output = dir.resolve("partial")
        var checks = 0
        try {
            assertThrows(IllegalStateException::class.java) {
                PinnedHttpsDownloader(policy, transport).download("https://media.example/file", output, 200_000) {
                    ++checks >= 3
                }
            }
            assertTrue(checks >= 3)
            assertFalse(output.exists())
        } finally { dir.delete() }
    }
}
