package com.portshield.client

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import android.widget.*

class MainActivity : Activity() {
    private lateinit var statusText: TextView
    private lateinit var logText: TextView
    private lateinit var scrollView: ScrollView
    private lateinit var msgInput: EditText

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        requestNecessaryPermissions()

        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(40, 60, 40, 40)
            setBackgroundColor(0xFF0B1120.toInt())
        }
        statusText = TextView(this).apply {
            text = ShieldService.statusMessage
            textSize = 18f
            setTextColor(if (ShieldService.isConnected) 0xFF4ADE80.toInt() else 0xFF38BDF8.toInt())
        }
        msgInput = EditText(this).apply {
            hint = "Message..."
            setTextColor(0xFFFFFFFF.toInt())
            setHintTextColor(0xFF94A3B8.toInt())
        }
        val sendBtn = Button(this).apply {
            text = "SEND"
            setOnClickListener {
                val t = msgInput.text.toString()
                if (t.isNotEmpty()) {
                    ShieldService.sendData(t)
                    appendLog("[You]: $t")
                    msgInput.text.clear()
                }
            }
        }
        logText = TextView(this).apply {
            text = ""
            textSize = 13f
            setTextColor(0xFF4ADE80.toInt())
        }
        scrollView = ScrollView(this).apply {
            setPadding(0, 30, 0, 0)
            addView(logText)
        }
        layout.addView(statusText)
        layout.addView(msgInput)
        layout.addView(sendBtn)
        layout.addView(scrollView)
        setContentView(layout)

        ShieldService.onUpdate = { msg, conn ->
            statusText.text = msg
            statusText.setTextColor(if (conn) 0xFF4ADE80.toInt() else 0xFFEF4444.toInt())
        }
        ShieldService.onLog = { line -> appendLog(line) }

        val srvIntent = Intent(this, ShieldService::class.java)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) startForegroundService(srvIntent)
        else startService(srvIntent)
    }

    private fun requestNecessaryPermissions() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            if (checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 101)
            }
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
            if (!pm.isIgnoringBatteryOptimizations(packageName)) {
                try {
                    val intent = Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS).apply {
                        data = Uri.parse("package:$packageName")
                    }
                    startActivity(intent)
                } catch (_: Exception) {}
            }
        }
    }

    private fun appendLog(line: String) {
        logText.append("\n$line")
        scrollView.post { scrollView.fullScroll(ScrollView.FOCUS_DOWN) }
    }
}
