package com.bobine.app.display

import android.os.Handler
import android.os.Looper
import com.bobine.app.BobineContract
import com.bobine.app.BobineForegroundService
import com.bobine.app.MainActivity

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
