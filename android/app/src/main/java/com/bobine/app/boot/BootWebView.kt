package com.bobine.app.boot

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.os.Handler
import android.util.Log
import android.view.View
import android.webkit.ConsoleMessage
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import com.bobine.app.network.BackendEndpoint

private const val RETRY_AFTER_ERROR_MS = 400L
private const val SPLASH_FADE_MS = 350L

@SuppressLint("SetJavaScriptEnabled")
fun configureBobineWebView(webView: WebView, consoleTag: String) {
    webView.settings.javaScriptEnabled = true
    webView.settings.domStorageEnabled = true
    webView.settings.databaseEnabled = true
    webView.settings.mediaPlaybackRequiresUserGesture = false
    webView.settings.cacheMode = WebSettings.LOAD_DEFAULT
    webView.setRendererPriorityPolicy(WebView.RENDERER_PRIORITY_IMPORTANT, false)
    webView.webChromeClient = object : WebChromeClient() {
        override fun onConsoleMessage(message: ConsoleMessage): Boolean {
            Log.d(consoleTag, "${message.message()} (${message.sourceId()}:${message.lineNumber()})")
            return true
        }
    }
}

open class BootWebViewClient(
    private val context: Context,
    private val splash: View,
    private val handler: Handler,
    private val retry: () -> Unit,
) : WebViewClient() {
    private var hasLoadedSuccessfully = false
    private var lastPageFailed = false

    override fun onPageStarted(view: WebView, url: String?, favicon: Bitmap?) {
        lastPageFailed = false
    }

    override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
        if (!request.isForMainFrame) return
        lastPageFailed = true
        handler.postDelayed({
            if (!hasLoadedSuccessfully) retry()
        }, RETRY_AFTER_ERROR_MS)
    }

    override fun onPageFinished(view: WebView, url: String?) {
        if (lastPageFailed || hasLoadedSuccessfully || url == null || !BackendEndpoint.isBackendUrl(context, url)) return
        hasLoadedSuccessfully = true
        splash.animate()
            .alpha(0f)
            .setDuration(SPLASH_FADE_MS)
            .withEndAction { splash.visibility = View.GONE }
    }
}
