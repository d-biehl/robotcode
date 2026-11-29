package dev.robotcode.robotcode4ij

import org.junit.Assert.assertEquals
import com.intellij.openapi.util.SystemInfo
import org.junit.Assert.assertNull
import org.junit.Assume.assumeTrue
import org.junit.Test

class RobotCodeWslPathMapperTest {

    private val localhost = "\\\\wsl.localhost\\"
    private val ubuntu = WslPathMapper("Ubuntu", localhost, "/mnt/", listOf('C', 'D'))

    @Test
    fun filesInsideTheDistribution() {
        assertEquals("/home/u/p/a.robot", ubuntu.toWsl("\\\\wsl.localhost\\Ubuntu\\home\\u\\p\\a.robot"))
        assertEquals("\\\\wsl.localhost\\Ubuntu\\home\\u\\p\\a.robot", ubuntu.toIde("/home/u/p/a.robot"))
        assertEquals("/", ubuntu.toWsl("\\\\wsl.localhost\\Ubuntu"))
    }

    // the platform parses the folder, which it does only on Windows
    @Test
    fun aFolderShownWithWslDollarKeepsThatPrefix() {
        assumeTrue(SystemInfo.isWindows)
        val mapper = WslPathMapper.forFolder("\\\\wsl$\\Ubuntu\\home\\u\\p", "Ubuntu", localhost, "/mnt/", listOf('C'))

        assertEquals("/home/u/p", mapper.toWsl("\\\\wsl$\\Ubuntu\\home\\u\\p"))
        assertEquals("\\\\wsl$\\Ubuntu\\home\\u\\p\\a.robot", mapper.toIde("/home/u/p/a.robot"))
        assertEquals(listOf("file://wsl$/Ubuntu/=/", "file:///C:/=/mnt/c/"), mapper.pathMappingOptions)
    }

    // the roots of the Python path come as the paths of virtual files, with forward slashes
    @Test
    fun pythonPathEntriesBecomePathsInsideTheDistribution() {
        val entries = listOf("//wsl.localhost/Ubuntu/home/u/p", "C:/work/p/src", "//server/share/lib", "E:/lib")

        assertEquals(listOf("/home/u/p", "/mnt/c/work/p/src"), wslPythonPathEntries(entries, ubuntu))
        assertEquals(entries, wslPythonPathEntries(entries, null))
    }

    @Test
    fun aFolderOnADriveGetsTheDefaultPrefix() {
        val mapper = WslPathMapper.forFolder("C:\\work\\p", "Ubuntu", localhost, "/mnt/", listOf('C'))

        assertEquals("\\\\wsl.localhost\\Ubuntu\\home\\u", mapper.toIde("/home/u"))
    }

    @Test
    fun filesOnAWindowsDrive() {
        assertEquals("/mnt/c/work/p/a.robot", ubuntu.toWsl("C:\\work\\p\\a.robot"))
        assertEquals("/mnt/c/work/a.robot", ubuntu.toWsl("c:/work/a.robot"))
        assertEquals("C:\\work\\p\\a.robot", ubuntu.toIde("/mnt/c/work/p/a.robot"))
        assertEquals("C:\\", ubuntu.toIde("/mnt/c"))

        val rootMount = WslPathMapper("Ubuntu", localhost, "/", listOf('C'))
        assertEquals("/c/work/p/a.robot", rootMount.toWsl("C:\\work\\p\\a.robot"))
        assertEquals("C:\\work\\p\\a.robot", rootMount.toIde("/c/work/p/a.robot"))
    }

    @Test
    fun theLongestRootWins() {
        assertEquals("C:\\x", ubuntu.toIde("/mnt/c/x"))
        assertEquals("\\\\wsl.localhost\\Ubuntu\\mnt\\cx\\y", ubuntu.toIde("/mnt/cx/y"))
    }

    @Test
    fun pathsThatTheDistributionCannotReach() {
        assertNull(ubuntu.toWsl("\\\\wsl.localhost\\Debian\\home\\u\\p"))
        assertNull(ubuntu.toWsl("\\\\server\\share\\p"))
        assertNull(ubuntu.toWsl("E:\\work\\p"))
    }

    @Test
    fun optionValuesInTheFormOfTheIdesUris() {
        assertEquals(
            listOf("file://wsl.localhost/Ubuntu/=/", "file:///C:/=/mnt/c/", "file:///D:/=/mnt/d/"),
            ubuntu.pathMappingOptions
        )
    }

    @Test
    fun spacesStayAsTheyAre() {
        val path = "\\\\wsl.localhost\\Ubuntu\\home\\u\\robot project\\a.robot"
        assertEquals("/home/u/robot project/a.robot", ubuntu.toWsl(path))
    }

    @Test
    fun argumentsOfAProcessInsideTheDistribution() {
        val arguments = wslRobotCodeArguments(
            "/mnt/c/plugins/robotcode4ij/data/bundled/tool/robotcode",
            ubuntu.pathMappingOptions.take(2),
            robotCodeArguments(listOf("--log"), "json", true, true, listOf("dev"), listOf("discover", "all"))
        )

        assertEquals(
            listOf(
                "-u", "-X", "utf8", "/mnt/c/plugins/robotcode4ij/data/bundled/tool/robotcode",
                "--path-mapping", "file://wsl.localhost/Ubuntu/=/", "--path-mapping", "file:///C:/=/mnt/c/",
                "--log", "--format", "json", "--no-color", "--no-pager", "-p", "dev", "discover", "all"
            ),
            arguments
        )
    }
}
