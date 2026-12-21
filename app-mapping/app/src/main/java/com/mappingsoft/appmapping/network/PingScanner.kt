package com.mappingsoft.appmapping.network

import android.content.Context
import android.net.ConnectivityManager
import android.net.wifi.WifiManager
import com.mappingsoft.appmapping.model.DiscoveredDevice
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.Inet4Address
import java.net.InetAddress
import java.net.NetworkInterface
import java.net.URL
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.Collections
import java.util.Enumeration

class PingScanner(
    private val context: Context
) {
    suspend fun scan(defaultPort: Int): List<DiscoveredDevice> = withContext(Dispatchers.IO) {
        val localIp = resolveLocalIpv4Address() ?: return@withContext emptyList()
        val prefix = localIp.substringBeforeLast(".", "")

        if (prefix.isBlank()) {
            return@withContext emptyList()
        }

        val semaphore = Semaphore(MAX_CONCURRENT_REQUESTS)
        val devices = coroutineScope {
            (1..254).map { host ->
                val candidateIp = "$prefix.$host"
                async {
                    semaphore.withPermit {
                        probeDevice(candidateIp, defaultPort)
                    }
                }
            }.awaitAll()
        }.filterNotNull()

        devices
            .distinctBy { "${it.ip}:${it.port}" }
            .sortedWith(
                compareBy<DiscoveredDevice> { ipv4SortKey(it.ip) }
                    .thenBy { it.host.lowercase() }
            )
    }

    private fun probeDevice(ip: String, defaultPort: Int): DiscoveredDevice? {
        var connection: HttpURLConnection? = null
        return try {
            val url = URL("http://$ip:$defaultPort/api/ping")
            connection = (url.openConnection() as? HttpURLConnection) ?: return null
            connection.requestMethod = "GET"
            connection.connectTimeout = REQUEST_TIMEOUT_MS
            connection.readTimeout = REQUEST_TIMEOUT_MS
            connection.instanceFollowRedirects = false
            connection.doInput = true

            if (connection.responseCode != HttpURLConnection.HTTP_OK) {
                return null
            }

            val body = connection.inputStream.bufferedReader().use { it.readText() }
            val payload = JSONObject(body)
            if (payload.optString("service") != SERVICE_ID) {
                return null
            }

            val host = payload.optString("host").trim().ifBlank { ip }
            val reportedIp = payload.optString("ip").trim().ifBlank { ip }
            val reportedPort = payload.optInt("port", defaultPort).coerceIn(1, 65535)

            DiscoveredDevice(
                host = host,
                ip = reportedIp,
                port = reportedPort
            )
        } catch (_: Exception) {
            null
        } finally {
            connection?.disconnect()
        }
    }

    private fun resolveLocalIpv4Address(): String? {
        val activeIp = resolveActiveNetworkIpv4Address()
        if (activeIp != null && isLanIpv4(activeIp)) {
            return activeIp
        }

        val wifiIp = resolveWifiIpv4Address()
        if (wifiIp != null && isLanIpv4(wifiIp)) {
            return wifiIp
        }

        return resolveInterfaceIpv4Address()
    }

    private fun resolveActiveNetworkIpv4Address(): String? {
        val connectivityManager = context.applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return null
        val activeNetwork = connectivityManager.activeNetwork ?: return null
        val linkProperties = connectivityManager.getLinkProperties(activeNetwork) ?: return null

        for (linkAddress in linkProperties.linkAddresses) {
            val address = linkAddress.address
            if (address is Inet4Address && !address.isLoopbackAddress) {
                return address.hostAddress
            }
        }
        return null
    }

    @Suppress("DEPRECATION")
    private fun resolveWifiIpv4Address(): String? {
        val wifiManager = context.applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager
            ?: return null
        val ipAddress = wifiManager.connectionInfo?.ipAddress ?: return null
        if (ipAddress == 0) {
            return null
        }

        return try {
            val bytes = ByteBuffer
                .allocate(4)
                .order(ByteOrder.LITTLE_ENDIAN)
                .putInt(ipAddress)
                .array()
            InetAddress.getByAddress(bytes).hostAddress
        } catch (_: Exception) {
            null
        }
    }

    private fun resolveInterfaceIpv4Address(): String? {
        val interfaces = NetworkInterface.getNetworkInterfaces() ?: return null
        for (network in interfaces.asList()) {
            if (!network.isUp || network.isLoopback) {
                continue
            }
            for (address in network.inetAddresses.asList()) {
                val ipv4 = (address as? Inet4Address)?.hostAddress ?: continue
                if (isLanIpv4(ipv4)) {
                    return ipv4
                }
            }
        }
        return null
    }

    private fun isLanIpv4(ip: String): Boolean {
        val parts = ip.split(".")
        if (parts.size != 4) {
            return false
        }
        if (ip.startsWith("127.")) {
            return false
        }
        return parts.all { segment ->
            segment.toIntOrNull()?.let { value -> value in 0..255 } == true
        }
    }

    private fun ipv4SortKey(ip: String): Long {
        val parts = ip.split(".")
        if (parts.size != 4) {
            return Long.MAX_VALUE
        }
        var result = 0L
        for (part in parts) {
            val value = part.toLongOrNull() ?: return Long.MAX_VALUE
            result = (result shl 8) or value
        }
        return result
    }

    private fun <T> Enumeration<T>.asList(): List<T> = Collections.list(this)

    private companion object {
        const val SERVICE_ID = "piano_mapping_game"
        const val REQUEST_TIMEOUT_MS = 350
        const val MAX_CONCURRENT_REQUESTS = 32
    }
}
