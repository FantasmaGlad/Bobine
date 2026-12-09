package com.bobine.app.boot

import android.content.Context
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

object PythonRuntime {
    @Volatile
    private var appContext: Context? = null

    fun init(context: Context) {
        appContext = context.applicationContext
    }

    @Synchronized
    fun get(): Python {
        if (!Python.isStarted()) Python.start(AndroidPlatform(checkNotNull(appContext) { "PythonRuntime.init missing" }))
        return Python.getInstance()
    }
}
