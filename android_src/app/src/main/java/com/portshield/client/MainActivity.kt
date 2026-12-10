package com.portshield.client

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.*
import android.widget.*
import okhttp3.*
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.NetworkInterface
import java.security.KeyStore
import java.security.SecureRandom
import java.security.cert.X509Certificate
import java.util.Collections
import java.util.concurrent.TimeUnit
import javax.net.ssl.*

class MainActivity : Activity() {
    private var webSocket: WebSocket? = null
    private lateinit var statusText: TextView
    private lateinit var logText: TextView
    private lateinit var scrollView: ScrollView
    private lateinit var msgInput: EditText
    private val handler = Handler(Looper.getMainLooper())
    private var isDestroyedFlag = false
    private var clientRole = "FULL_ACCESS"
    private var clientName = "Client"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(40, 60, 40, 40)
            setBackgroundColor(0xFF0B1120.toInt())
        }
        statusText = TextView(this).apply { text = "Connecting..."; textSize = 18f; setTextColor(0xFF38BDF8.toInt()) }
        msgInput = EditText(this).apply { hint = "Message..."; setTextColor(0xFFFFFFFF.toInt()); setHintTextColor(0xFF94A3B8.toInt()) }
        val sendBtn = Button(this).apply { text = "SEND"; setOnClickListener { sendData() } }
        logText = TextView(this).apply { text = ""; textSize = 13f; setTextColor(0xFF4ADE80.toInt()) }
        scrollView = ScrollView(this).apply { setPadding(0, 30, 0, 0); addView(logText) }
        layout.addView(statusText); layout.addView(msgInput); layout.addView(sendBtn); layout.addView(scrollView)
        setContentView(layout)
        connectSecurely()
    }

    private fun appendLog(line: String) {
        runOnUiThread { logText.append("\n$line"); scrollView.post { scrollView.fullScroll(ScrollView.FOCUS_DOWN) } }
    }

    private fun scheduleReconnect() {
        if (!isDestroyedFlag) handler.postDelayed({ connectSecurely() }, 5000)
    }

    private fun getDeviceInfo(): String {
        val bm = getSystemService(Context.BATTERY_SERVICE) as BatteryManager
        val bat = bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        val intent = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val st = intent?.getIntExtra(Intent.EXTRA_STATUS, -1) ?: -1
        val chg = st == BatteryManager.BATTERY_STATUS_CHARGING || st == BatteryManager.BATTERY_STATUS_FULL
        return "Model: ${Build.MANUFACTURER} ${Build.MODEL} | Android: ${Build.VERSION.RELEASE} | Battery: $bat% (${if (chg) "Charging" else "Discharging"})"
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
                    runOnUiThread { statusText.text = "Connected: $clientName [$clientRole]"; statusText.setTextColor(0xFF4ADE80.toInt()) }
                    ws.send(JSONObject().put("type", "HELLO").put("role", clientRole).put("payload", "Online: $clientName [$clientRole]").toString())
                    appendLog("[System]: Connected as $clientName ($clientRole)")
                }
                override fun onMessage(ws: WebSocket, text: String) {
                    try {
                        val json = JSONObject(text)
                        if (json.optString("type") == "CMD") {
                            val cmd = json.optString("payload", "")
                            appendLog("[CMD]: $cmd")
                            val res = executeCommand(cmd)
                            ws.send(JSONObject().put("type", "CMD_RES").put("role", clientRole).put("payload", res).toString())
                        } else { appendLog("[Server]: ${json.optString("reply", text)}") }
                    } catch (e: Exception) { appendLog("[Server]: $text") }
                }
                override fun onClosed(ws: WebSocket, code: Int, reason: String) {
                    runOnUiThread { statusText.text = "Disconnected. Retrying..."; statusText.setTextColor(0xFFFBBF24.toInt()) }
                    scheduleReconnect()
                }
                override fun onFailure(ws: WebSocket, t: Throwable, response: Response?) {
                    runOnUiThread { statusText.text = "Failed: ${t.message}"; statusText.setTextColor(0xFFEF4444.toInt()) }
                    scheduleReconnect()
                }
            })
        } catch (e: Exception) { statusText.text = "Error: ${e.message}" }
    }

    private fun sendData() {
        val text = msgInput.text.toString()
        if (text.isNotEmpty()) {
            webSocket?.send(JSONObject().put("type", "DATA").put("role", clientRole).put("payload", text).toString())
            appendLog("[You]: $text")
            msgInput.text.clear()
        }
    }

    override fun onDestroy() {
        isDestroyedFlag = true; handler.removeCallbacksAndMessages(null)
        webSocket?.close(1000, "Closed"); super.onDestroy()
    }
}
