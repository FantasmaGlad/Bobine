package com.bobine.app.network

import android.util.Log
import com.bobine.app.BobineContract
import com.bobine.app.boot.PythonRuntime
import java.net.Inet4Address
import java.net.InetAddress

private const val TAG = "LanAddress"

object LanAddress {

    fun pick(wired: Collection<List<InetAddress>>, wifi: Collection<List<InetAddress>>): String? =
        firstUsable(wired) ?: firstUsable(wifi)

    private fun firstUsable(networks: Collection<List<InetAddress>>): String? =
        networks.asSequence()
            .flatten()
            .firstOrNull { it is Inet4Address && !it.isLoopbackAddress && !it.isLinkLocalAddress }
            ?.hostAddress

    fun publish(ip: String?) {
        Thread({
            try {
                val environ = PythonRuntime.get().getModule("os").get("environ") ?: return@Thread
                if (ip == null) {
                    environ.callAttr("pop", BobineContract.LAN_IP_ENV, null)
                } else {
                    environ.callAttr("__setitem__", BobineContract.LAN_IP_ENV, ip)
                }
                Log.i(TAG, "Adresse du reseau local : ${ip ?: "aucune"}")
            } catch (e: Exception) {
                Log.w(TAG, "Publication de l'adresse locale impossible : ${e.message}")
            }
        }, "bobine-lan-address").start()
    }
}
