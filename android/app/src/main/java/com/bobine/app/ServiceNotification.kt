package com.bobine.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context

private const val NOTIFICATION_CHANNEL_ID = "bobine_service"

const val SERVICE_NOTIFICATION_ID = 1

fun serviceNotification(context: Context): Notification {
    val channel = NotificationChannel(NOTIFICATION_CHANNEL_ID, context.getString(R.string.app_name), NotificationManager.IMPORTANCE_LOW)
    context.getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
    return Notification.Builder(context, NOTIFICATION_CHANNEL_ID)
        .setContentTitle(context.getString(R.string.app_name))
        .setContentText(context.getString(R.string.service_notification_text))
        .setSmallIcon(android.R.drawable.ic_media_play)
        .setContentIntent(openApp(context))
        .setOngoing(true)
        .build()
}

fun noticeNotification(context: Context, title: String, text: String): Notification =
    Notification.Builder(context, NOTIFICATION_CHANNEL_ID)
        .setContentTitle(title)
        .setContentText(text)
        .setSmallIcon(android.R.drawable.ic_dialog_info)
        .setContentIntent(openApp(context))
        .setAutoCancel(true)
        .build()

private fun openApp(context: Context): PendingIntent =
    PendingIntent.getActivity(context, 0, context.packageManager.getLaunchIntentForPackage(context.packageName), PendingIntent.FLAG_IMMUTABLE)
