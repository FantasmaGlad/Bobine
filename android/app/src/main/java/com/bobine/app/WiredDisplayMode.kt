package com.bobine.app

import android.os.Handler
import android.os.Looper

object WiredDisplayMode {
    @Volatile
    var effective: String? = null
        private set

    fun set(mode: String) {
        if (mode !in BobineContract.WIRED_MODES || mode == effective) return
        effective = mode
        Handler(Looper.getMainLooper()).post {
            BobineForegroundService.notifyDisplayStateChanged()
            MainActivity.activeActivity?.get()?.followWiredMode()
        }
    }
}
