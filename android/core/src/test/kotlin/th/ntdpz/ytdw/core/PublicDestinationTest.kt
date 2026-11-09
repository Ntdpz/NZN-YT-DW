package th.ntdpz.ytdw.core

import java.net.InetAddress
import org.junit.Assert.*
import org.junit.Test

class PublicDestinationTest {
    private fun ip(value: String) = InetAddress.getByName(value)
    @Test fun mixedResolutionAndPrivateLiteralsFailClosed() {
        val policy = PublicDestination { listOf(ip("8.8.8.8"), ip("127.0.0.1")) }
        assertThrows(IllegalArgumentException::class.java) { policy.resolve("https://video.example/path") }
        for (value in listOf("10.0.0.1", "100.64.1.1", "169.254.169.254", "172.20.0.1",
            "192.168.1.1", "192.0.2.1", "198.18.0.1", "203.0.113.1", "224.0.0.1")) {
            assertFalse(value, PublicDestination.publicAddress(ip(value)))
        }
        assertTrue(PublicDestination.publicAddress(ip("8.8.8.8")))
        assertFalse(PublicDestination.publicAddress(ip("::ffff:192.168.1.1")))
    }
    @Test fun ipv6LocalTranslationAndTransitionAreDenied() {
        for (value in listOf("::1", "fc00::1", "fe80::1", "64:ff9b::a9fe:a9fe",
            "2002:c0a8:0101::1", "2001:db8::1", "2001::1", "3ffe::1")) {
            assertFalse(value, PublicDestination.publicAddress(ip(value)))
        }
        assertTrue(PublicDestination.publicAddress(ip("2606:4700:4700::1111")))
    }
    @Test fun httpsRedirectIsRevalidatedAndResolutionIsPinned() {
        var calls = 0
        val policy = PublicDestination { host -> calls++; if (host == "safe.example") listOf(ip("8.8.8.8")) else listOf(ip("192.168.1.1")) }
        val first = policy.resolve("https://safe.example/video")
        assertEquals(1, calls)
        assertEquals(ip("8.8.8.8"), first.addresses.single())
        assertThrows(IllegalArgumentException::class.java) { policy.redirect(first.url, "https://private.example/file") }
        assertThrows(IllegalArgumentException::class.java) { policy.redirect(first.url, "//private.example/file") }
        for (url in listOf("http://safe.example/video", "https://user@safe.example/video",
            "https://safe.example:444/video", "file:///etc/passwd", "https://safe.example/video#fragment")) {
            assertThrows(IllegalArgumentException::class.java) { policy.resolve(url) }
        }
    }
}
