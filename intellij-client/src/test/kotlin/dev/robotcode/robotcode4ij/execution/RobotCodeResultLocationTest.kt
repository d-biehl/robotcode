package dev.robotcode.robotcode4ij.execution

import com.intellij.openapi.vfs.VirtualFileManager
import com.intellij.util.Urls.newLocalFileUrl
import com.intellij.util.Urls.newUrl
import org.junit.Assert.assertEquals
import org.junit.Test

/** The file and line that a result's location URL, built as the converter and the run markers build it, gives back. */
class RobotCodeResultLocationTest {

    private fun locationUrl(source: String, line: Int): String {
        return newUrl("robotcode", "/", newLocalFileUrl(source).toString())
            .addParameters(mapOf("line" to line.toString())).toString()
    }

    private fun parsed(source: String, line: Int): ResultLocation? =
        resultLocation(VirtualFileManager.extractPath(locationUrl(source, line)))

    @Test
    fun aFileInsideAWslDistributionKeepsItsLeadingDoubleSlash() {
        assertEquals(
            ResultLocation("//wsl.localhost/Ubuntu/home/u/p/a.robot", 4),
            parsed("\\\\wsl.localhost\\Ubuntu\\home\\u\\p\\a.robot", 4)
        )
    }

    @Test
    fun aFileOnADrive() {
        assertEquals(ResultLocation("C:/work/p/a.robot", 4), parsed("C:\\work\\p\\a.robot", 4))
    }

    @Test
    fun aPosixFile() {
        assertEquals(ResultLocation("/home/u/p/a.robot", 0), parsed("/home/u/p/a.robot", 0))
    }
}
