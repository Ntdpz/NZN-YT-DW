package th.ntdpz.ytdw.prototype

import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import org.junit.Rule
import org.junit.Test

/** Exercises the real form/queue owner, without starting a network task. */
class MobileUiInstrumentedTest {
    @get:Rule val compose = createAndroidComposeRule<MainActivity>()

    @Test fun mobileNavigationQualityAndQueueActions() {
        compose.onNodeWithText("ดาวน์โหลดจากลิงก์").assertIsDisplayed()
        compose.onNodeWithText("ตรวจเครื่องมือ").assertDoesNotExist()
        compose.onNodeWithText("MP3").performClick()
        compose.onNodeWithText("เลือก").performClick()
        compose.onNodeWithText("128 kbps").performClick()
        compose.onNodeWithText("128 kbps").assertIsDisplayed()
        compose.onNode(hasSetTextAction()).performTextInput("https://youtu.be/BaW_jenozKc")
        compose.onNodeWithText("เพิ่มลงคิว").performClick()
        compose.waitUntil(10_000) { compose.onAllNodesWithText("รอเริ่ม").fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithText("คิวดาวน์โหลด").assertIsDisplayed()
        compose.onNodeWithText("MP3 · 128 kbps").assertIsDisplayed()
        compose.onNodeWithText("นำออก").performScrollTo().performClick()
        compose.onNodeWithText("ยกเลิกแล้ว").assertIsDisplayed()
        compose.onNodeWithText("ลองใหม่").performClick()
        compose.onNodeWithText("รอเริ่ม").assertIsDisplayed()
        compose.onNodeWithText("นำออก").performClick()
        compose.onNodeWithText("อื่น ๆ").performClick()
        compose.onNodeWithText("ตรวจเครื่องมือ").assertIsDisplayed()
        compose.onNodeWithText("โหลด").performClick()
        compose.onNodeWithText("ดาวน์โหลดจากลิงก์").assertIsDisplayed()
    }

    @Test fun unsafeLinkShowsInlineErrorAndRetainsDraft() {
        compose.onNode(hasSetTextAction()).performTextInput("https://localhost/watch?v=BaW_jenozKc")
        compose.onNodeWithText("เพิ่มลงคิว").performClick()
        compose.onNodeWithText("ต้นแบบรับเฉพาะลิงก์ YouTube").assertExists()
        compose.onNode(hasSetTextAction()).assertTextContains("https://localhost/watch?v=BaW_jenozKc")
    }
}
