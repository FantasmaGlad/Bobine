package com.bobine.app.network

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PageRouteTest {

    @Test
    fun aPhoneKeepsTheScreenPagesOfItsBackend() {
        for (path in listOf("/grid", "/grid/", "/screen/", "/cinema/")) {
            assertTrue(path, PageRoute.staysInApp(isTv = false, onBackend = true, host = "127.0.0.1", path = path))
        }
    }

    @Test
    fun aPhoneSendsTheOtherPagesOfItsBackendToTheBrowser() {
        for (path in listOf("", "/", "/settings/", "/gridlock")) {
            assertFalse(path, PageRoute.staysInApp(isTv = false, onBackend = true, host = "127.0.0.1", path = path))
        }
    }

    @Test
    fun aPhoneSendsAScreenPathOfAnotherHostToTheBrowser() {
        for (path in listOf("/grid", "/grid/", "/screen/", "/cinema/")) {
            assertFalse(path, PageRoute.staysInApp(isTv = false, onBackend = false, host = "example.org", path = path))
        }
    }

    @Test
    fun aTelevisionKeepsLoopbackPagesOnly() {
        assertTrue(PageRoute.staysInApp(isTv = true, onBackend = true, host = "127.0.0.1", path = "/settings/"))
        assertTrue(PageRoute.staysInApp(isTv = true, onBackend = false, host = "localhost", path = "/"))
        assertFalse(PageRoute.staysInApp(isTv = true, onBackend = false, host = "example.org", path = "/grid"))
    }
}
