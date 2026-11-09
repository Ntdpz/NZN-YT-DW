package th.ntdpz.ytdw.core

import java.io.Closeable
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.net.InetSocketAddress
import java.net.Socket
import javax.net.ssl.SNIHostName
import javax.net.ssl.SSLSocket
import javax.net.ssl.SSLSocketFactory

/** One HTTPS media object at a time. URLs and every redirect are resolved before connecting. */
class PinnedHttpsDownloader(
    private val destinations: PublicDestination,
    private val transport: Transport = TlsTransport(),
) {
    interface Transport { fun open(target: PinnedDestination): Response }
    class Response(
        val status: Int,
        val headers: Map<String, String>,
        val body: InputStream,
        private val connection: Closeable,
    ) : Closeable {
        fun header(name: String): String? = headers[name.lowercase()]
        override fun close() = connection.close()
    }

    fun download(url: String, output: File, maxBytes: Long, cancelled: () -> Boolean = { false }): Long {
        require(maxBytes in 1..8_000_000_000L)
        require(!output.exists()) { "ไฟล์ชั่วคราวมีอยู่แล้ว" }
        var target = destinations.resolve(url)
        var created = false
        try {
            repeat(6) { hop ->
                check(!cancelled()) { "ยกเลิกดาวน์โหลด" }
                transport.open(target).use { response ->
                    if (response.status in setOf(301, 302, 303, 307, 308)) {
                        check(hop < 5) { "redirect มากเกินไป" }
                        val location = response.header("location") ?: error("redirect ไม่มี Location")
                        target = destinations.redirect(target.url, location)
                        return@repeat
                    }
                    check(response.status == 200) { "HTTP ${response.status}" }
                    check(response.header("content-encoding")?.lowercase() in listOf(null, "identity")) {
                        "ไม่รองรับ Content-Encoding"
                    }
                    val length = response.header("content-length")?.toLongOrNull()
                    if (response.header("content-length") != null) check(length != null && length >= 0 && length <= maxBytes) {
                        "ขนาดไฟล์ไม่ถูกต้องหรือเกินกำหนด"
                    }
                    check(output.createNewFile()) { "สร้างไฟล์ชั่วคราวไม่สำเร็จ" }
                    created = true
                    var copied = 0L
                    output.outputStream().use { sink ->
                        val bytes = ByteArray(64 * 1024)
                        while (true) {
                            check(!cancelled()) { "ยกเลิกดาวน์โหลด" }
                            if (length != null && copied == length) break
                            val wanted = if (length == null) bytes.size else minOf(bytes.size.toLong(), length - copied).toInt()
                            val count = response.body.read(bytes, 0, wanted)
                            if (count < 0) break
                            copied += count
                            check(copied <= maxBytes) { "ไฟล์เกินขนาดที่อนุญาต" }
                            sink.write(bytes, 0, count)
                        }
                    }
                    check(length == null || copied == length) { "ดาวน์โหลดไม่ครบ" }
                    return copied
                }
            }
            error("redirect มากเกินไป")
        } catch (failure: Exception) {
            if (created) output.delete() // This call created the app-owned output; never touches existing files.
            throw failure
        }
    }

    /** TLS uses a checked numeric address while preserving original hostname for SNI and verification. */
    class TlsTransport : Transport {
        override fun open(target: PinnedDestination): Response {
            var last: IOException? = null
            for (address in target.addresses) {
                val raw = Socket()
                try {
                    raw.connect(InetSocketAddress(address, 443), 10_000)
                    raw.soTimeout = 15_000
                    val tls = SSLSocketFactory.getDefault().let { it as SSLSocketFactory }
                        .createSocket(raw, target.host, 443, true) as SSLSocket
                    tls.soTimeout = 15_000
                    val params = tls.sslParameters
                    params.endpointIdentificationAlgorithm = "HTTPS"
                    params.serverNames = listOf(SNIHostName(target.host))
                    tls.sslParameters = params
                    tls.startHandshake()
                    val path = (target.url.rawPath?.takeIf { it.isNotEmpty() } ?: "/") +
                        (target.url.rawQuery?.let { "?$it" } ?: "")
                    val request = "GET $path HTTP/1.1\r\nHost: ${target.host}\r\nUser-Agent: YT-DW-Android-Prototype/0.2\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n"
                    tls.outputStream.write(request.toByteArray(Charsets.US_ASCII))
                    tls.outputStream.flush()
                    val input = tls.inputStream.buffered()
                    val statusLine = readLine(input)
                    val parts = statusLine.split(' ', limit = 3)
                    check(parts.size >= 2 && parts[0].startsWith("HTTP/1.") && parts[1].length == 3) { "HTTP response ไม่ถูกต้อง" }
                    val status = parts[1].toInt()
                    val headers = mutableMapOf<String, String>()
                    var count = 0
                    while (true) {
                        val line = readLine(input)
                        if (line.isEmpty()) break
                        check(++count <= 100 && ':' in line) { "HTTP headers ไม่ถูกต้อง" }
                        val key = line.substringBefore(':').lowercase()
                        val value = line.substringAfter(':').trim()
                        check(!headers.containsKey(key) || key !in setOf("content-length", "transfer-encoding", "location")) {
                            "HTTP header ซ้ำ"
                        }
                        headers[key] = value
                    }
                    val transfer = headers["transfer-encoding"]?.lowercase()
                    check(transfer in listOf(null, "chunked")) { "Transfer-Encoding ไม่รองรับ" }
                    check(!(transfer == "chunked" && headers.containsKey("content-length"))) { "HTTP framing ขัดกัน" }
                    val body = if (transfer == "chunked") ChunkedInput(input) else input
                    return Response(status, headers, body, tls)
                } catch (failure: Exception) {
                    raw.close()
                    if (failure is IOException) { last = failure; continue }
                    throw failure
                }
            }
            throw last ?: IOException("เชื่อมต่อปลายทางไม่ได้")
        }

        private fun readLine(input: InputStream): String {
            val bytes = ArrayList<Byte>()
            while (true) {
                val c = input.read()
                if (c < 0) throw IOException("HTTP response ขาดตอน")
                if (c == 10) {
                    check(bytes.isNotEmpty() && bytes.last() == 13.toByte()) { "HTTP line ending ไม่ถูกต้อง" }
                    bytes.removeAt(bytes.lastIndex)
                    return bytes.toByteArray().toString(Charsets.ISO_8859_1)
                }
                check(bytes.size < 8192) { "HTTP header line ยาวเกินไป" }
                bytes.add(c.toByte())
            }
        }

        private inner class ChunkedInput(private val input: InputStream) : InputStream() {
            private var remaining = 0L
            private var done = false
            override fun read(): Int {
                val one = ByteArray(1)
                return if (read(one, 0, 1) < 0) -1 else one[0].toInt() and 255
            }
            override fun read(b: ByteArray, off: Int, len: Int): Int {
                if (len == 0) return 0
                if (done) return -1
                if (remaining == 0L) {
                    val line = readLine(input)
                    val token = line.substringBefore(';')
                    check(token.length in 1..16 && token.all { it in "0123456789abcdefABCDEF" }) { "HTTP chunk ไม่ถูกต้อง" }
                    remaining = token.toLong(16)
                    if (remaining == 0L) {
                        var trailers = 0
                        while (readLine(input).isNotEmpty()) check(++trailers <= 20) { "HTTP trailers มากเกินไป" }
                        done = true
                        return -1
                    }
                }
                val n = input.read(b, off, minOf(len.toLong(), remaining).toInt())
                if (n < 0) throw IOException("HTTP chunk ขาดตอน")
                remaining -= n
                if (remaining == 0L) check(input.read() == 13 && input.read() == 10) { "HTTP chunk ending ไม่ถูกต้อง" }
                return n
            }
        }
    }
}
