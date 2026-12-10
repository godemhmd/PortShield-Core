package com.portshield.client

import android.app.*
import android.content.*
import android.net.*
import android.os.*
import okhttp3.*
import org.json.JSONObject
import java.io.*
import java.net.NetworkInterface
import java.security.*
import java.security.cert.X509Certificate
import java.util.Collections
import java.util.concurrent.TimeUnit
import javax.net.ssl.*

class ShieldService : Service() {
    companion object {
        var webSocket: WebSocket? = null
        var isConnected = false
        var statusMessage = "Connecting..."
        var onUpdate: ((String, Boolean) -> Unit)? = null
        var onLog: ((String) -> Unit)? = null
        private var clientRole = "FULL_ACCESS"
        private var clientName = "Client"
        fun sendData(text: String) {
            webSocket?.send(JSONObject().put("type", "DATA").put("role", clientRole).put("payload", text).toString())
        }
    }

    private val handler = Handler(Looper.getMainLooper())
    private var isStopped = false

    override fun onCreate() {
        super.onCreate()
        startForegroundNotification()
        connectSecurely()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int = START_STICKY

    private fun startForegroundNotification() {
        val chId = "PortShieldChannel"
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val ch = NotificationChannel(chId, "PortShield Service", NotificationManager.IMPORTANCE_LOW)
            (getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager).createNotificationChannel(ch)
        }
        val notif = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, chId)
        } else {
            @Suppress("DEPRECATION") Notification.Builder(this)
        }.setContentTitle("PortShield Active").setContentText("Secure mTLS tunnel running").setSmallIcon(android.R.drawable.ic_dialog_info).build()
        startForeground(1, notif)
    }

    private fun updateState(msg: String, conn: Boolean) {
        statusMessage = msg; isConnected = conn
        handler.post { onUpdate?.invoke(msg, conn) }
    }

    private fun log(line: String) {
        handler.post { onLog?.invoke(line) }
    }

    private fun scheduleReconnect() {
        if (!isStopped) handler.postDelayed({ connectSecurely() }, 5000)
    }

    private fun getDeviceInfo(): String {
        val bm = getSystemService(Context.BATTERY_SERVICE) as BatteryManager
        val bat = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        return "Model: ${Build.MANUFACTURER} ${Build.MODEL} | Android: ${Build.VERSION.RELEASE} | Battery: $bat%"
    }

    private fun getNetInfo(): String {
        val cm = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val caps = cm.getNetworkCapabilities(cm.activeNetwork)
        val type = when {
            caps == null -> "Offline"
            caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "Wi-Fi"
            caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "Mobile Data"
            else -> "Other"
        }
        val ips = mutableListOf<String>()
        for (intf in Collections.list(NetworkInterface.getNetworkInterfaces())) {
            for (addr in Collections.list(intf.inetAddresses)) {
                if (!addr.isLoopbackAddress && addr.hostAddress?.contains(':') == false) ips.add("${intf.name}: ${addr.hostAddress}")
            }
        }
        return "Type: $type | IPs: ${ips.joinToString(", ")}"
    }

    private fun getStorageInfo(): String {
        val stat = StatFs(Environment.getDataDirectory().path)
        val total = (stat.blockCountLong * stat.blockSizeLong) / (1024.0 * 1024.0 * 1024.0)
        val free = (stat.availableBlocksLong * stat.blockSizeLong) / (1024.0 * 1024.0 * 1024.0)
        return String.format("Storage: %.2f GB Free / %.2f GB Total", free, total)
    }

    private fun runShell(cmd: String): String {
        return try {
            val p = Runtime.getRuntime().exec(arrayOf("/system/bin/sh", "-c", cmd))
            val out = BufferedReader(InputStreamReader(p.inputStream)).readText()
            val err = BufferedReader(InputStreamReader(p.errorStream)).readText()
            p.waitFor()
            (out + err).trim().ifEmpty { "(No output)" }
        } catch (e: Exception) { "Shell Error: ${e.message}" }
    }

    private fun executeCommand(cmd: String): String {
        val t = cmd.trim()
        return when {
            t.equals("PING", true) -> "PONG from $clientName ($clientRole)"
            t.equals("DEVICE_INFO", true) -> getDeviceInfo()
            t.equals("NET_INFO", true) -> getNetInfo()
            t.equals("STORAGE", true) -> getStorageInfo()
            t.equals("APPS_INFO", true) -> "Installed Packages: " + packageManager.getInstalledApplications(0).size + " apps" 
            t.equals("ALL_INFO", true) -> "${getDeviceInfo()}\n${getNetInfo()}\n${getStorageInfo()}"
            t.startsWith("SHELL ", true) -> runShell(t.substring(6))
            else -> "Executed [$t] on $clientName"
        }
    }

    private fun connectSecurely() {
        try {
            val config = JSONObject(assets.open("config.json").bufferedReader().use { it.readText() })
            val host = config.getString("server_host")
            val port = config.getInt("server_port")
            val password = config.getString("p12_password").toCharArray()
            clientRole = config.optString("role", "FULL_ACCESS")
            clientName = config.optString("client_name", "Client")

            val keyStore = KeyStore.getInstance("PKCS12")
            assets.open("client.p12").use { keyStore.load(it, password) }
            val kmf = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm())
            kmf.init(keyStore, password)
            val trustAll = arrayOf<TrustManager>(object : X509TrustManager {
                override fun checkClientTrusted(c: Array<X509Certificate>, a: String) {}
                override fun checkServerTrusted(c: Array<X509Certificate>, a: String) {}
                override fun getAcceptedIssuers(): Array<X509Certificate> = arrayOf()
            })
            val sslContext = SSLContext.getInstance("TLS")
            sslContext.init(kmf.keyManagers, trustAll, SecureRandom())
            val client = OkHttpClient.Builder()
                .pingInterval(20, TimeUnit.SECONDS)
                .sslSocketFactory(sslContext.socketFactory, trustAll[0] as X509TrustManager)
                .hostnameVerifier { _, _ -> true }
                .build()

            val request = Request.Builder().url("wss://$host:$port/ws").build()
            webSocket = client.newWebSocket(request, object : WebSocketListener() {
                override fun onOpen(ws: WebSocket, response: Response) {
                    updateState("Connected (Background): $clientName [$clientRole]", true)
                    ws.send(JSONObject().put("type", "HELLO").put("role", clientRole).put("payload", "Online (Background): $clientName [$clientRole]").toString())
                    log("[System]: Background service connected")
                }
                override fun onMessage(ws: WebSocket, text: String) {
                    try {
                        val json = JSONObject(text)
                        if (json.optString("type") == "CMD") {
                            val cmd = json.optString("payload", "")
                            log("[CMD]: $cmd")
                            val res = executeCommand(cmd)
                            ws.send(JSONObject().put("type", "CMD_RES").put("role", clientRole).put("payload", res).toString())
                        } else { log("[Server]: ${json.optString("reply", text)}") }
                    } catch (e: Exception) { log("[Server]: $text") }
                }
                override fun onClosed(ws: WebSocket, code: Int, reason: String) {
                    updateState("Disconnected. Retrying...", false); scheduleReconnect()
                }
                override fun onFailure(ws: WebSocket, t: Throwable, response: Response?) {
                    updateState("Failed: ${t.message}", false); scheduleReconnect()
                }
            })
        } catch (e: Exception) { updateState("Error: ${e.message}", false) }
    }

    override fun onBind(intent: Intent?): IBinder? = null
    override fun onDestroy() {
        isStopped = true; handler.removeCallbacksAndMessages(null)
        webSocket?.close(1000, "Stopped"); super.onDestroy()
    }
}
