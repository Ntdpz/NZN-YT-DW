package th.ntdpz.ytdw.core

import java.net.Inet4Address
import java.net.Inet6Address
import java.net.InetAddress
import java.net.URI

/** Initial egress building block; a caller must connect to one returned address, never re-resolve it. */
data class PinnedDestination(val url: URI, val host: String, val addresses: List<InetAddress>)

class PublicDestination(private val lookup: (String) -> List<InetAddress>) {
    fun resolve(value: String): PinnedDestination {
        require(value.length in 1..16_384 && value.none { it.code < 32 || it.code == 127 }) { "URL ปลายทางไม่ถูกต้อง" }
        val url = URI(value)
        require(url.scheme?.lowercase() == "https" && url.rawUserInfo == null && url.rawFragment == null &&
            url.port in listOf(-1, 443)) { "ปลายทางต้องเป็น HTTPS พอร์ต 443" }
        val host = url.host?.lowercase() ?: error("ปลายทางไม่มีชื่อโฮสต์")
        require(host.length in 1..253 && !host.endsWith('.') && !host.startsWith('.') &&
            host.all { it in 'a'..'z' || it in '0'..'9' || it == '.' || it == '-' }) { "ชื่อโฮสต์ไม่ถูกต้อง" }
        val addresses = lookup(host)
        require(addresses.isNotEmpty() && addresses.size <= 32 && addresses.all(::publicAddress)) {
            "ปลายทางเครือข่ายไม่ใช่สาธารณะ"
        }
        return PinnedDestination(url, host, addresses.toList())
    }

    fun redirect(from: URI, location: String): PinnedDestination = resolve(from.resolve(location).toString())

    companion object {
        fun publicAddress(address: InetAddress): Boolean {
            if (address.isAnyLocalAddress || address.isLoopbackAddress || address.isLinkLocalAddress ||
                address.isSiteLocalAddress || address.isMulticastAddress) return false
            val b = address.address.map { it.toInt() and 255 }
            return when (address) {
                is Inet4Address -> {
                    val a = b[0]; val c = b[1]; val d = b[2]
                    !(a == 0 || a == 10 || a == 127 || a >= 224 ||
                        (a == 100 && c in 64..127) || (a == 169 && c == 254) ||
                        (a == 172 && c in 16..31) || (a == 192 && c == 168) ||
                        (a == 192 && c == 0 && d == 0) || (a == 192 && c == 0 && d == 2) ||
                        (a == 192 && c == 88 && d == 99) ||
                        (a == 198 && c in 18..19) || (a == 198 && c == 51 && d == 100) ||
                        (a == 203 && c == 0 && d == 113))
                }
                is Inet6Address -> {
                    // Permit native global unicast only. Deny transition/translation addresses
                    // until their embedded IPv4 and platform routing semantics are reviewed.
                    (b[0] and 0xe0) == 0x20 &&
                        !(b[0] == 0x20 && b[1] == 0x01 && b[2] == 0x0d && b[3] == 0xb8) &&
                        !(b[0] == 0x20 && b[1] == 0x01 && b[2] == 0x00) &&
                        !(b[0] == 0x20 && b[1] == 0x02) &&
                        !(b[0] == 0x3f && b[1] == 0xfe)
                }
            }
        }
    }
}
