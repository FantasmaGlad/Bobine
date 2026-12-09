package com.bobine.app.bridge

import android.view.KeyEvent

const val NATIVE_INPUT_EVENT = "bobine:native-input"

private val PAD_BUTTONS = mapOf(
    KeyEvent.KEYCODE_BUTTON_A to 0,
    KeyEvent.KEYCODE_BUTTON_B to 1,
    KeyEvent.KEYCODE_BUTTON_X to 2,
    KeyEvent.KEYCODE_BUTTON_Y to 3,
    KeyEvent.KEYCODE_BUTTON_L1 to 4,
    KeyEvent.KEYCODE_BUTTON_R1 to 5,
    KeyEvent.KEYCODE_BUTTON_L2 to 6,
    KeyEvent.KEYCODE_BUTTON_R2 to 7,
    KeyEvent.KEYCODE_BUTTON_SELECT to 8,
    KeyEvent.KEYCODE_BUTTON_START to 9,
    KeyEvent.KEYCODE_BUTTON_THUMBL to 10,
    KeyEvent.KEYCODE_BUTTON_THUMBR to 11,
    KeyEvent.KEYCODE_BUTTON_MODE to 16,
)

sealed interface PadKey {
    data object Other : PadKey
    data object Held : PadKey
    data class Input(val source: String, val state: String) : PadKey
}

object NativeRemote {
    fun classify(keyCode: Int, action: Int, repeatCount: Int): PadKey {
        val button = PAD_BUTTONS[keyCode] ?: return PadKey.Other
        return when {
            action == KeyEvent.ACTION_UP -> PadKey.Input("pad:$button", "release")
            action == KeyEvent.ACTION_DOWN && repeatCount == 0 -> PadKey.Input("pad:$button", "press")
            else -> PadKey.Held
        }
    }

    fun script(input: PadKey.Input): String =
        "window.dispatchEvent(new CustomEvent('$NATIVE_INPUT_EVENT', " +
            "{ detail: { event: 'native_input', source: '${input.source}', state: '${input.state}' } }))"
}
