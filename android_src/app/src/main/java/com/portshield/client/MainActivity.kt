package com.portshield.client

import android.app.Activity
import android.os.Bundle
import android.widget.*
import okhttp3.*
import org.json.JSONObject
import java.security.KeyStore
import java.security.SecureRandom
import java.security.cert.X509Certificate
import javax.net.ssl.*

class MainActivity : Activity() {
    private var webSocket: WebSocket? = null
    private lateinit var statusText: TextView
    private lateinit var logText: TextView
    private lateinit var msgInput: EditText

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(40, 60, 40, 40)
            setBackgroundColor(0xFF0B1120.toInt())
        }
        statusText = TextView(this).apply {
            text = "Connecting..."
            textSize = 18f
            setTextColor(0xFF38BDF8.toInt())
        }
        msgInput = EditText(this).apply {
            hint = "Message..."
            setTextColor(0xFFFFFFFF.toInt())
            setHintTextColor(0xFF94A3B8.toInt())
        }
        val sendBtn = Button(this).apply {
            text = "Send"
            setOnClickListener { sendData() }
        }
        logText = TextView(this).apply {
            text = ""
            textSize = 14f
            setTextColor(0xFF4ADE80.toInt())
            setPadding(0, 30, 0, 0)
        }
        layout.addView(statusText)
        layout.addView(msgInput)
        layout.addView(sendBtn)
        layout.addView(logText)
        setContentView(layout)
        connectSecurely()
    }

    private fun connectSecurely() {
        try {
            val config = JSONObject(assets.open("config.json").bufferedReader().use { it.readText() })
            val host = config.getString("server_host")
            val port = config.getInt("server_port")
            val password = config.getString("p12_password").toCharArray()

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
                .sslSocketFactory(sslContext.socketFactory, trustAll[0] as X509TrustManager)
                .hostnameVerifier { _, _ -> true }
                .build()

            val request = Request.Builder().url("wss://$host:$port/ws").build()
            webSocket = client.newWebSocket(request, object : WebSocketListener() {
                override fun onOpen(ws: WebSocket, response: Response) {
                    runOnUiThread {
                        statusText.text = "Connected ($host:$port)"
                        statusText.setTextColor(0xFF4ADE80.toInt())
                    }
                }
                override fun onMessage(ws: WebSocket, text: String) {
                    runOnUiThread { logText.append("\n[Server]: $text") }
                }
                override fun onFailure(ws: WebSocket, t: Throwable, response: Response?) {
                    runOnUiThread {
                        statusText.text = "Failed: ${t.message}"
                        statusText.setTextColor(0xFFEF4444.toInt())
                    }
                }
            })
        } catch (e: Exception) {
            statusText.text = "Error: ${e.message}"
        }
    }

    private fun sendData() {
        val text = msgInput.text.toString()
        if (text.isNotEmpty()) {
            webSocket?.send(JSONObject().put("type", "DATA").put("payload", text).toString())
            logText.append("\n[You]: $text")
            msgInput.text.clear()
        }
    }
}
