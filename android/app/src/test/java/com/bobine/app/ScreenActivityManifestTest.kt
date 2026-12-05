package com.bobine.app

import java.io.File
import javax.xml.parsers.DocumentBuilderFactory
import org.junit.Assert.assertEquals
import org.junit.Test
import org.w3c.dom.Element

private const val ANDROID_NS = "http://schemas.android.com/apk/res/android"

class ScreenActivityManifestTest {

    private fun mainActivity(manifest: String): Element? {
        val factory = DocumentBuilderFactory.newInstance().apply { isNamespaceAware = true }
        val activities = factory.newDocumentBuilder().parse(File(manifest)).getElementsByTagName("activity")
        return (0 until activities.length)
            .map { activities.item(it) as Element }
            .firstOrNull { it.getAttributeNS(ANDROID_NS, "name") == ".MainActivity" }
    }

    @Test
    fun launcherAfterAnAutomaticOpeningReusesTheScreenInsteadOfStackingASecondPlayer() {
        assertEquals("singleTask", mainActivity("src/main/AndroidManifest.xml")?.getAttributeNS(ANDROID_NS, "launchMode"))
        assertEquals("", mainActivity("src/tv/AndroidManifest.xml")?.getAttributeNS(ANDROID_NS, "launchMode"))
    }
}
