package com.bobine.app.network

import android.net.ConnectivityManager
import android.net.LinkProperties
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.util.Log
import com.bobine.app.ServiceLocks
import java.net.InetAddress
import java.util.concurrent.ConcurrentHashMap

private const val TAG = "NetworkWatch"

class NetworkWatch(private val manager: ConnectivityManager, private val locks: ServiceLocks) {
    private val defaultCallback = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) {
            Log.i(TAG, "Reseau disponible (network=$network) - re-acquisition du verrou multicast mDNS")
            locks.refreshNetwork()
            publish()
        }

        override fun onLost(network: Network) = publish()
    }

    private val wiredAddresses = ConcurrentHashMap<Network, List<InetAddress>>()
    private val wifiAddresses = ConcurrentHashMap<Network, List<InetAddress>>()

    private fun lanCallback(addresses: MutableMap<Network, List<InetAddress>>) = object : ConnectivityManager.NetworkCallback() {
        override fun onLinkPropertiesChanged(network: Network, linkProperties: LinkProperties) {
            addresses[network] = linkProperties.linkAddresses.map { it.address }
            publish()
        }

        override fun onLost(network: Network) {
            addresses.remove(network)
            publish()
        }
    }

    private val lanCallbacks = listOf(
        NetworkCapabilities.TRANSPORT_WIFI to lanCallback(wifiAddresses),
        NetworkCapabilities.TRANSPORT_ETHERNET to lanCallback(wiredAddresses),
    )

    private fun publish() = LanAddress.publish(LanAddress.pick(wiredAddresses.values, wifiAddresses.values))

    fun start() {
        try {
            manager.registerDefaultNetworkCallback(defaultCallback)
        } catch (e: Exception) {
            Log.w(TAG, "Echec de l'enregistrement du callback reseau (re-acquisition multicast desactivee) : ${e.message}")
        }
        try {
            for ((transport, callback) in lanCallbacks) {
                manager.registerNetworkCallback(NetworkRequest.Builder().addTransportType(transport).addCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN).build(), callback)
            }
        } catch (e: Exception) {
            Log.w(TAG, "Echec de l'enregistrement du callback LAN : ${e.message}")
        }
    }

    fun stop() {
        try {
            manager.unregisterNetworkCallback(defaultCallback)
            lanCallbacks.forEach { (_, callback) -> manager.unregisterNetworkCallback(callback) }
        } catch (e: Exception) {
            Log.w(TAG, "Echec du desenregistrement du callback reseau : ${e.message}")
        }
    }
}
