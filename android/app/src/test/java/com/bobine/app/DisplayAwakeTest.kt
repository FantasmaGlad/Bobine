package com.bobine.app

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class DisplayAwakeTest {

    @Test
    fun screenPagesKeepTheDisplayOn() {
        for (path in listOf("/kiosk", "/kiosk/", "/cinema/", "/radio/", "/signage/", "/screen/")) assertTrue(path, DisplayAwake.isScreenPath(path))
    }

    @Test
    fun administrationPagesFollowTheSystemTimeout() {
        for (path in listOf(null, "/", "/grid/", "/settings/", "/radios/", "/kioskish")) assertFalse(path.toString(), DisplayAwake.isScreenPath(path))
    }
}
