package com.bobine.app.display

import android.hardware.display.DisplayManager
import android.view.Display
import com.bobine.app.BobineContract

const val WIRED_SCREEN_PATH = "/screen/?output=${BobineContract.WIRED_OUTPUT}"

fun externalDisplays(displayManager: DisplayManager): List<Display> =
    displayManager.displays
        .filter { it.displayId != Display.DEFAULT_DISPLAY && (it.flags and Display.FLAG_PRIVATE) == 0 }
        .sortedByDescending { (it.flags and Display.FLAG_PRESENTATION) != 0 }

fun builtInScreenPath(isTv: Boolean, externalCount: Int, wiredMode: String? = null): String = when {
    isTv -> "/kiosk"
    wiredMode == BobineContract.WIRED_MODE_HEADLESS -> WIRED_SCREEN_PATH
    wiredMode == BobineContract.WIRED_MODE_DUAL_SCREEN -> "/grid/"
    externalCount == 0 -> WIRED_SCREEN_PATH
    else -> "/grid/"
}
