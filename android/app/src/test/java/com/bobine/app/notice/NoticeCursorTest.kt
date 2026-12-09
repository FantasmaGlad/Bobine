package com.bobine.app.notice

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NoticeCursorTest {

    @Test
    fun theFirstRequestAsksForWhatHappenedSinceTheStart() {
        assertEquals("/api/notifications?after=0&since=1796800000", NoticeCursor(1796800000).path())
    }

    @Test
    fun theNextRequestFollowsTheLastEventShown() {
        val cursor = NoticeCursor(1796800000)
        assertTrue(cursor.shows(9, listOf(4, 7)))
        assertEquals("/api/notifications?after=7&since=1796800000", cursor.path())
    }

    @Test
    fun anEmptyPageSkipsToTheEndOfTheActivityLog() {
        val cursor = NoticeCursor(1796800000)
        assertTrue(cursor.shows(12, emptyList()))
        assertEquals("/api/notifications?after=12&since=1796800000", cursor.path())
    }

    @Test
    fun anEmptiedActivityLogStartsTheFeedOver() {
        val cursor = NoticeCursor(1796800000)
        cursor.shows(40, listOf(40))
        assertFalse(cursor.shows(2, listOf(2)))
        assertEquals("/api/notifications?after=0&since=1796800000", cursor.path())
        assertTrue(cursor.shows(2, listOf(2)))
    }
}
