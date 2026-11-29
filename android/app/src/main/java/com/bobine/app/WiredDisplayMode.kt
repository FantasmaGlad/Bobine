package com.bobine.app

import android.os.Handler
import android.os.Looper

object WiredDisplayMode {
    const val DUAL_SCREEN = "dual_screen"
    const val HEADLESS = "headless"
    private val VALID = setOf(DUAL_SCREEN, HEADLESS)

    @Volatile
    var effective: String? = null
        private set

    fun set(mode: String) {
        if (mode !in VALID || mode == effective) return
        effective = mode
        Handler(Looper.getMainLooper()).post {
            BobineForegroundService.notifyDisplayStateChanged()
            MainActivity.activeActivity?.get()?.followWiredMode()
        }
    }
}
