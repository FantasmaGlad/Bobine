package com.bobine.app.display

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

    @Test
    fun unsetInactivityTimeoutFollowsTheManufacturerDefault() {
        assertTrue(DisplayAwake.inactivitySleepActive(null))
        assertTrue(DisplayAwake.inactivitySleepActive("14400000"))
    }

    @Test
    fun disabledInactivityTimeoutIsLeftAlone() {
        for (stored in listOf("-1", "0")) assertFalse(stored, DisplayAwake.inactivitySleepActive(stored))
    }
}
