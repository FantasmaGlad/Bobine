package com.bobine.app.bridge

import android.view.KeyEvent
import org.junit.Assert.assertEquals
import org.junit.Test

class NativeRemoteTest {

    @Test
    fun gamepadButtonsUseTheStandardGamepadIndexes() {
        val expected = mapOf(
            KeyEvent.KEYCODE_BUTTON_A to "pad:0",
            KeyEvent.KEYCODE_BUTTON_B to "pad:1",
            KeyEvent.KEYCODE_BUTTON_X to "pad:2",
            KeyEvent.KEYCODE_BUTTON_Y to "pad:3",
            KeyEvent.KEYCODE_BUTTON_L1 to "pad:4",
            KeyEvent.KEYCODE_BUTTON_R1 to "pad:5",
            KeyEvent.KEYCODE_BUTTON_SELECT to "pad:8",
            KeyEvent.KEYCODE_BUTTON_START to "pad:9",
        )
        for ((keyCode, source) in expected) {
            assertEquals(PadKey.Input(source, "press"), NativeRemote.classify(keyCode, KeyEvent.ACTION_DOWN, 0))
            assertEquals(PadKey.Input(source, "release"), NativeRemote.classify(keyCode, KeyEvent.ACTION_UP, 0))
        }
    }

    @Test
    fun heldButtonsAreSwallowedWithoutRepeating() {
        assertEquals(PadKey.Held, NativeRemote.classify(KeyEvent.KEYCODE_BUTTON_A, KeyEvent.ACTION_DOWN, 3))
    }

    @Test
    fun remoteKeysStayWithTheWebView() {
        for (keyCode in listOf(KeyEvent.KEYCODE_DPAD_UP, KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_BACK, KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE, KeyEvent.KEYCODE_VOLUME_UP)) {
            assertEquals(PadKey.Other, NativeRemote.classify(keyCode, KeyEvent.ACTION_DOWN, 0))
        }
    }

    @Test
    fun theScriptCarriesTheServerMessageShape() {
        assertEquals(
            "window.dispatchEvent(new CustomEvent('bobine:native-input', " +
                "{ detail: { event: 'native_input', source: 'pad:2', state: 'press' } }))",
            NativeRemote.script(PadKey.Input("pad:2", "press")),
        )
    }
}
