package dev.robotcode.robotcode4ij.lsp.features

import com.intellij.testFramework.fixtures.BasePlatformTestCase
import org.eclipse.lsp4j.MarkupContent
import org.eclipse.lsp4j.MarkupKind

class RobotHoverFeatureTest : BasePlatformTestCase() {

    private fun contentOf(kind: String, value: String): String? {
        val file = myFixture.configureByText("suite.robot", "*** Test Cases ***\nFirst\n    Log    x\n")
        return RobotHoverFeature().getContent(MarkupContent(kind, value), file)
    }

    // the documentation shows a header without text as a large gap between the heading and the table
    fun testAnEmptyTableHeaderIsRemoved() {
        val markdown = "#### Arguments:\n\n| | | | |\n|:--|:--|:--|:--|\n| `user` | | | |\n"

        val html = contentOf(MarkupKind.MARKDOWN, markdown)!!

        assertFalse(html.contains("<thead>"))
        assertTrue(html.contains("<code>user</code>"))
    }

    fun testATableHeaderWithTextStays() {
        val markdown = "| Name | Default |\n|:--|:--|\n| `user` | |\n"

        val html = contentOf(MarkupKind.MARKDOWN, markdown)!!

        assertTrue(html.contains("<thead>"))
        assertTrue(html.contains("Name"))
        assertTrue(html.contains("<code>user</code>"))
    }

    fun testPlainTextStaysAsItIs() {
        assertEquals("first line\nsecond line", contentOf(MarkupKind.PLAINTEXT, "first line\nsecond line"))
    }
}
