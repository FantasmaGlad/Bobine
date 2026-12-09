package com.bobine.app.notice

import android.app.NotificationManager
import android.content.Context
import android.os.Handler
import android.util.Log
import com.bobine.app.network.BackendEndpoint
import com.bobine.app.noticeNotification
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

private const val TAG = "NoticePoller"
private const val POLL_INTERVAL_MS = 15_000L
private const val TIMEOUT_MS = 5000
private const val FIRST_NOTICE_ID = 1000
private const val NOTICE_ID_SPAN = 1000

class NoticePoller(private val context: Context, private val handler: Handler) {
    private val cursor = NoticeCursor(System.currentTimeMillis() / 1000)
    private val tick = Runnable { Thread { poll() }.start() }
    @Volatile private var running = false
    @Volatile private var failing = false

    fun start() {
        running = true
        handler.postDelayed(tick, POLL_INTERVAL_MS)
    }

    fun stop() {
        running = false
        handler.removeCallbacks(tick)
    }

    private fun poll() {
        try {
            BackendEndpoint.url(context, cursor.path())?.let { show(JSONObject(fetch(it))) }
            if (failing) Log.i(TAG, "Fil des notifications de nouveau lisible")
            failing = false
        } catch (e: Exception) {
            if (!failing) Log.w(TAG, "Fil des notifications illisible", e)
            failing = true
        }
        if (running) handler.postDelayed(tick, POLL_INTERVAL_MS)
    }

    private fun fetch(url: String): String {
        val connection = URL(url).openConnection() as HttpURLConnection
        connection.connectTimeout = TIMEOUT_MS
        connection.readTimeout = TIMEOUT_MS
        try {
            return connection.inputStream.use { it.readBytes().toString(Charsets.UTF_8) }
        } finally {
            connection.disconnect()
        }
    }

    private fun show(feed: JSONObject) {
        val items = feed.getJSONArray("items")
        val rows = (0 until items.length()).map(items::getJSONObject)
        if (!cursor.shows(feed.getLong("last_id"), rows.map { it.getLong("id") })) return
        val manager = context.getSystemService(NotificationManager::class.java) ?: return
        for (row in rows) {
            val title = row.getString("title")
            val text = if (row.isNull("detail")) title else row.getString("detail")
            manager.notify(FIRST_NOTICE_ID + (row.getLong("id") % NOTICE_ID_SPAN).toInt(), noticeNotification(context, title, text))
        }
    }
}
