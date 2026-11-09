package th.ntdpz.ytdw.prototype.engine

import th.ntdpz.ytdw.core.PublicDestination
import java.io.Closeable
import java.io.InputStream
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket
import java.security.SecureRandom
import java.util.Base64
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.Semaphore
import kotlin.concurrent.thread

/** Authenticated CONNECT-only broker for pinned yt-dlp diagnostics. It never decrypts TLS. */
class LoopbackConnectProxy(private val destinations: PublicDestination = PublicDestination {
    InetAddress.getAllByName(it).toList()
}) : Closeable {
    private val secret = ByteArray(24).also { SecureRandom().nextBytes(it) }
    private val token = Base64.getUrlEncoder().withoutPadding().encodeToString(secret)
    private val expectedAuth = "Basic " + Base64.getEncoder().encodeToString("ytdw:$token".toByteArray())
    private val listener = ServerSocket(0, 8, InetAddress.getByName("127.0.0.1"))
    private val connections = ConcurrentHashMap.newKeySet<Socket>()
    private val permits = Semaphore(8)
    @Volatile private var closed = false
    val url: String = "http://ytdw:$token@127.0.0.1:${listener.localPort}"
    private val acceptor = thread(name = "ytdw-connect-accept", isDaemon = true) {
        while (!closed) {
            val client = try { listener.accept() } catch (_: Exception) { break }
            if (!permits.tryAcquire()) { client.close(); continue }
            connections.add(client)
            thread(name = "ytdw-connect-client", isDaemon = true) {
                try { handle(client) } finally {
                    connections.remove(client)
                    client.close()
                    permits.release()
                }
            }
        }
    }

    private fun line(input: InputStream): String {
        val bytes = ArrayList<Byte>()
        while (true) {
            val c = input.read()
            if (c < 0 || bytes.size >= 8192) error("proxy request ไม่ถูกต้อง")
            if (c == 10) {
                check(bytes.isNotEmpty() && bytes.last() == 13.toByte())
                bytes.removeAt(bytes.lastIndex)
                return bytes.toByteArray().toString(Charsets.ISO_8859_1)
            }
            bytes.add(c.toByte())
        }
    }

    private fun reply(client: Socket, status: String) {
        client.getOutputStream().write("HTTP/1.1 $status\r\nConnection: close\r\n\r\n".toByteArray(Charsets.US_ASCII))
        client.getOutputStream().flush()
    }

    private fun handle(client: Socket) {
        client.soTimeout = 20_000
        try {
            val input = client.getInputStream().buffered()
            val request = line(input)
            var auth: String? = null
            var count = 0
            while (true) {
                val header = line(input)
                if (header.isEmpty()) break
                check(++count <= 50)
                if (header.startsWith("Proxy-Authorization:", ignoreCase = true)) {
                    check(auth == null)
                    auth = header.substringAfter(':').trim()
                }
            }
            if (auth != expectedAuth) { reply(client, "407 Proxy Authentication Required"); return }
            val match = Regex("CONNECT ([A-Za-z0-9.-]+):443 HTTP/1\\.[01]").matchEntire(request)
                ?: run { reply(client, "403 Forbidden"); return }
            val target = try { destinations.resolve("https://${match.groupValues[1]}/") }
                catch (_: Exception) { reply(client, "403 Forbidden"); return }
            var upstream: Socket? = null
            try {
                for (address in target.addresses) {
                    val candidate = Socket()
                    try {
                        candidate.connect(InetSocketAddress(address, 443), 10_000)
                        upstream = candidate
                        break
                    } catch (_: Exception) { candidate.close() }
                }
                val remote = upstream ?: run { reply(client, "502 Bad Gateway"); return }
                connections.add(remote)
                remote.soTimeout = 20_000
                reply(client, "200 Connection Established")
                val reverse = thread(name = "ytdw-connect-reverse", isDaemon = true) {
                    relay(remote, client)
                }
                relay(client, remote)
                reverse.join(2_000)
            } finally {
                upstream?.let { connections.remove(it); it.close() }
            }
        } catch (_: Exception) {
            // Invalid requests and closed sockets are intentionally silent; do not log URLs or credentials.
        }
    }

    private fun relay(source: Socket, destination: Socket) {
        try {
            val bytes = ByteArray(64 * 1024)
            while (!closed) {
                val n = source.getInputStream().read(bytes)
                if (n < 0) break
                destination.getOutputStream().write(bytes, 0, n)
            }
        } catch (_: Exception) { /* Timeout, cancel or remote close. */ }
        try { destination.shutdownOutput() } catch (_: Exception) { }
    }

    override fun close() {
        closed = true
        listener.close()
        connections.toList().forEach { it.close() }
        acceptor.join(2_000)
    }
}
