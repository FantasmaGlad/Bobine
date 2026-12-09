package com.bobine.app.network

import com.bobine.app.display.DisplayAwake

object PageRoute {
    private val LOOPBACK = setOf("127.0.0.1", "localhost")

    fun staysInApp(isTv: Boolean, onBackend: Boolean, host: String, path: String): Boolean =
        if (isTv) host in LOOPBACK
        else onBackend && (path == "/grid" || path.startsWith("/grid/") || DisplayAwake.isScreenPath(path))
}
