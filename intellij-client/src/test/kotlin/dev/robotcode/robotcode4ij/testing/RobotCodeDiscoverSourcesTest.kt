package dev.robotcode.robotcode4ij.testing

import dev.robotcode.robotcode4ij.WslPathMapper
import org.junit.Assert.assertEquals
import org.junit.Test

class RobotCodeDiscoverSourcesTest {

    private fun result(suiteSource: String, testSource: String, uri: String) = decodeDiscoverResult(
        """
        {"items": [{"type": "suite", "id": "s", "name": "S", "longname": "S", "source": "$suiteSource", "uri": "$uri",
          "children": [
            {"type": "test", "id": "t", "name": "T", "longname": "S.T", "source": "$testSource", "uri": "$uri"}
          ]}]}
        """.trimIndent()
    )

    private fun sources(result: RobotCodeDiscoverResult): List<String?> {
        val suite = result.items!!.single()
        return listOf(suite.source, suite.children!!.single().source)
    }

    @Test
    fun sourcesInsideTheDistributionBecomeTheFilesTheIdeShows() {
        val mapper = WslPathMapper("Ubuntu", "\\\\wsl.localhost\\", "/mnt/", listOf('C'))
        val uri = "file://wsl.localhost/Ubuntu/home/u/p/tests/a.robot"

        val mapped = result("/home/u/p/tests", "/home/u/p/tests/a.robot", uri).withSources(mapper::toIde)

        val folder = "\\\\wsl.localhost\\Ubuntu\\home\\u\\p\\tests"
        assertEquals(listOf(folder, "$folder\\a.robot"), sources(mapped))
        assertEquals(uri, mapped.items!!.single().uri)
        assertEquals(
            "C:\\work\\p\\a.robot",
            result("/mnt/c/work/p", "/mnt/c/work/p/a.robot", "file:///C:/work/p/a.robot").withSources(mapper::toIde)
                .items!!.single().children!!.single().source
        )
    }

    @Test
    fun aSourceWithoutAMappingStaysAsItIs() {
        val local = result("/home/u/p/tests", "/home/u/p/tests/a.robot", "file:///home/u/p/tests/a.robot")

        assertEquals(local, local.withSources { null })
    }

    @Test
    fun aUncUriWhoseHostIsNoHostNameGetsTheFormOfTheServer() {
        assertEquals("file://wsl$/Ubuntu/home/u/a.robot", uncHostForm("file:////wsl$/Ubuntu/home/u/a.robot"))
        assertEquals("file://wsl.localhost/Ubuntu/a.robot", uncHostForm("file://wsl.localhost/Ubuntu/a.robot"))
        assertEquals("file:///C:/work/a.robot", uncHostForm("file:///C:/work/a.robot"))
    }
}
