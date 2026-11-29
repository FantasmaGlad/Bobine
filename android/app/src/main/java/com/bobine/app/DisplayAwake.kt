package com.bobine.app

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.provider.Settings
import android.util.Log

private const val TAG = "DisplayAwake"
private const val ATTENTIVE_TIMEOUT = "attentive_timeout"
private const val NEVER = -1
private val SCREEN_PATHS = listOf("/kiosk", "/cinema", "/radio", "/signage", "/screen")

object DisplayAwake {
    fun isScreenPath(path: String?): Boolean =
        path != null && SCREEN_PATHS.any { path == it || path.startsWith("$it/") }

    fun disableInactivitySleep(context: Context) {
        if (context.checkSelfPermission(Manifest.permission.WRITE_SECURE_SETTINGS) != PackageManager.PERMISSION_GRANTED) {
            Log.i(TAG, "Mise en veille pour inactivite laissee au systeme : adb shell pm grant ${context.packageName} android.permission.WRITE_SECURE_SETTINGS")
            return
        }
        val resolver = context.contentResolver
        val current = Settings.Secure.getInt(resolver, ATTENTIVE_TIMEOUT, NEVER)
        if (current == NEVER) return
        Settings.Secure.putInt(resolver, ATTENTIVE_TIMEOUT, NEVER)
        Log.i(TAG, "Mise en veille pour inactivite desactivee (etait ${current / 60000} min)")
    }
}
