package com.bobine.app.network

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.net.InetAddress

class LanAddressTest {

    private fun addresses(vararg literals: String): List<InetAddress> = literals.map { InetAddress.getByName(it) }

    @Test
    fun aWiredNetworkWinsOverWifi() {
        assertEquals("192.168.1.20", LanAddress.pick(listOf(addresses("192.168.1.20")), listOf(addresses("192.168.1.30"))))
    }

    @Test
    fun wifiServesWhenNoWiredNetworkHasAnAddress() {
        assertEquals("10.0.0.7", LanAddress.pick(listOf(addresses("fe80::1")), listOf(addresses("10.0.0.7"))))
    }

    @Test
    fun loopbackLinkLocalAndIpv6AddressesAreSkipped() {
        val wired = listOf(addresses("127.0.0.1", "169.254.3.4", "fd00::5", "fe80::2"), addresses("172.16.0.9"))
        assertEquals("172.16.0.9", LanAddress.pick(wired, emptyList()))
    }

    @Test
    fun noUsableAddressGivesNone() {
        assertNull(LanAddress.pick(listOf(addresses("127.0.0.1")), listOf(addresses("169.254.0.1"))))
        assertNull(LanAddress.pick(emptyList(), emptyList()))
    }
}
