package com.bobine.app.display

import org.junit.Assert.assertEquals
import org.junit.Test

class ExternalDisplaysTest {

    @Test
    fun aPhoneWithoutExternalScreenShowsTheWiredOutput() {
        assertEquals("/screen/?output=cable", builtInScreenPath(isTv = false, externalCount = 0))
    }

    @Test
    fun aPhoneWithAnExternalScreenIsTheTouchPanel() {
        assertEquals("/grid/", builtInScreenPath(isTv = false, externalCount = 1))
    }

    @Test
    fun aTvShowsTheKiosk() {
        assertEquals("/kiosk", builtInScreenPath(isTv = true, externalCount = 0))
        assertEquals("/kiosk", builtInScreenPath(isTv = true, externalCount = 2))
    }

    @Test
    fun theWiredModeSettingWinsOverTheHardware() {
        assertEquals("/screen/?output=cable", builtInScreenPath(isTv = false, externalCount = 1, wiredMode = "headless"))
        assertEquals("/grid/", builtInScreenPath(isTv = false, externalCount = 0, wiredMode = "dual_screen"))
        assertEquals("/kiosk", builtInScreenPath(isTv = true, externalCount = 1, wiredMode = "dual_screen"))
    }
}
