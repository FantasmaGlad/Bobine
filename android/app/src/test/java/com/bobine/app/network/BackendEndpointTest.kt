package com.bobine.app.network

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BackendEndpointTest {

    @Test
    fun localPagesOfTheRunningBackendMatch() {
        for (url in listOf("http://127.0.0.1:1903", "http://127.0.0.1:1903/", "http://127.0.0.1:1903/screen/?output=cable#top")) {
            assertTrue(url, BackendEndpoint.matches(url, 1903))
        }
    }

    @Test
    fun otherOriginsNeverMatch() {
        val foreign = listOf(
            null,
            "",
            "http://127.0.0.1:1903@example.org/",
            "http://127.0.0.1:19030/",
            "http://127.0.0.1:1903.example.org/",
            "http://user@127.0.0.1:1903/",
            "https://127.0.0.1:1903/",
            "http://localhost:1903/",
            "http://127.0.0.1/",
            "http://127.0.0.1:1903 /",
        )
        for (url in foreign) assertFalse(url.toString(), BackendEndpoint.matches(url, 1903))
    }
}
