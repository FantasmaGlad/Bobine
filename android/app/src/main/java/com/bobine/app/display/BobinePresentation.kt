package com.bobine.app.display

import android.app.Presentation
import android.content.Context
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Display
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.WindowManager
import android.webkit.WebView
import com.bobine.app.boot.BootWebViewClient
import com.bobine.app.boot.buildBootSplash
import com.bobine.app.boot.configureBobineWebView
import com.bobine.app.bridge.ThemeColors
import com.bobine.app.network.BackendEndpoint

private const val BACKEND_POLL_MS = 200L

class BobinePresentation(context: Context, display: Display) : Presentation(context, display) {

    private val handler = Handler(Looper.getMainLooper())
    var webView: WebView? = null
        private set

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        window?.let { win ->
            win.addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE)
            if (context !is android.app.Activity) {
                if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O) {
                    win.setType(WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY)
                } else {
                    @Suppress("DEPRECATION")
                    win.setType(WindowManager.LayoutParams.TYPE_SYSTEM_ALERT)
                }
            }
        }

        val rootLayout = android.widget.FrameLayout(context).apply {
            setBackgroundColor(android.graphics.Color.parseColor("#0b0e14"))
        }

        val presentationBackground = android.graphics.Color.parseColor("#0b0e14")
        val presentationText = android.graphics.Color.parseColor("#94a3b8")
        val splashLayout = buildBootSplash(context, presentationBackground, presentationText, ThemeColors.load(context).accent, 160, 24, 56, 15f)

        val webView = WebView(context)
        this.webView = webView
        webView.isFocusable = true
        webView.isFocusableInTouchMode = true
        configureBobineWebView(webView, "BobinePresentationConsole")
        webView.webViewClient = BootWebViewClient(context, splashLayout, handler) { loadWhenBackendReady() }
        rootLayout.addView(webView, android.widget.FrameLayout.LayoutParams(
            android.widget.FrameLayout.LayoutParams.MATCH_PARENT,
            android.widget.FrameLayout.LayoutParams.MATCH_PARENT
        ))
        rootLayout.addView(splashLayout)
        setContentView(rootLayout)
        loadWhenBackendReady()
        webView.onResume()
    }

    private var loadRetry = Runnable { }

    private fun loadWhenBackendReady() {
        handler.removeCallbacks(loadRetry)
        val url = BackendEndpoint.url(context, WIRED_SCREEN_PATH)
        if (url != null) {
            webView?.loadUrl(url)
        } else {
            loadRetry = Runnable { loadWhenBackendReady() }
            handler.postDelayed(loadRetry, BACKEND_POLL_MS)
        }
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (webView?.dispatchKeyEvent(event) == true) {
            return true
        }
        return super.dispatchKeyEvent(event)
    }

    override fun dispatchGenericMotionEvent(event: MotionEvent): Boolean {
        if (webView?.dispatchGenericMotionEvent(event) == true) {
            return true
        }
        return super.dispatchGenericMotionEvent(event)
    }

    override fun dispatchTouchEvent(event: MotionEvent): Boolean {
        if (webView?.dispatchTouchEvent(event) == true) {
            return true
        }
        return super.dispatchTouchEvent(event)
    }

    override fun onStop() {
        handler.removeCallbacks(loadRetry)
        webView?.onPause()
        super.onStop()
    }
}
