package com.bobine.app

import android.hardware.display.DisplayManager
import android.view.Display

fun externalDisplays(displayManager: DisplayManager): List<Display> =
    displayManager.displays
        .filter { it.displayId != Display.DEFAULT_DISPLAY && (it.flags and Display.FLAG_PRIVATE) == 0 }
        .sortedByDescending { (it.flags and Display.FLAG_PRESENTATION) != 0 }

fun builtInScreenPath(isTv: Boolean, externalCount: Int, wiredMode: String? = null): String = when {
    isTv -> "/kiosk"
    wiredMode == WiredDisplayMode.HEADLESS -> "/screen/?output=cable"
    wiredMode == WiredDisplayMode.DUAL_SCREEN -> "/grid/"
    externalCount == 0 -> "/screen/?output=cable"
    else -> "/grid/"
}
