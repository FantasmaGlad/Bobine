package com.bobine.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Log
import androidx.core.content.ContextCompat
import com.bobine.app.bridge.StartOnBoot

private const val TAG = "BootReceiver"

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val action = intent.action ?: return
        val afterUpdate = action == Intent.ACTION_MY_PACKAGE_REPLACED
        if (!afterUpdate && !StartOnBoot.isEnabled(context)) {
            Log.i(TAG, "Demarrage automatique desactive ($action) : rien a relancer")
            return
        }
        Log.i(TAG, "Relance de Bobine apres $action")
        try {
            ContextCompat.startForegroundService(
                context,
                Intent(context, BobineForegroundService::class.java).putExtra(BobineForegroundService.EXTRA_LAUNCH_SCREEN, true),
            )
        } catch (e: Exception) {
            Log.w(TAG, "Demarrage du service refuse : ${e.message}")
        }
    }
}
