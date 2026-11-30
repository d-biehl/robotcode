package dev.robotcode.robotcode4ij.execution

import com.intellij.execution.process.NopProcessHandler
import com.intellij.execution.target.HostPort
import com.intellij.execution.target.ResolvedPortBinding
import com.intellij.execution.target.TargetEnvironment
import com.intellij.execution.target.TargetEnvironment.TargetPortBinding
import com.intellij.execution.target.TargetPlatform
import com.intellij.execution.target.TargetedCommandLine
import com.intellij.execution.target.local.LocalTargetEnvironmentRequest
import com.intellij.openapi.progress.ProgressIndicator
import dev.robotcode.robotcode4ij.WslPathMapper
import dev.robotcode.robotcode4ij.configuration.RobotCodeProjectConfiguration
import dev.robotcode.robotcode4ij.debugging.pythonPathMappings
import dev.robotcode.robotcode4ij.wslRunPathMapper
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import java.net.InetAddress
import java.net.ServerSocket

/** The paths of a run inside a WSL distribution, as robotcode, the debuggers and the IDE get them. */
class RobotCodeWslRunWordsTest {

    private val localhost = "\\\\wsl.localhost\\"

    // the mapper of a run of "Ubuntu" in [workingDirectory], with the drive C:
    private fun runMapper(workingDirectory: String) =
        wslRunPathMapper(workingDirectory, "Ubuntu", "/mnt/", localhost, listOf('C'))

    // the words of a run with a WSL Python added as a local interpreter
    private fun wslWords(mapper: WslPathMapper) = RunWords.plain { wslArgumentPath(mapper, it) }

    private val prefixed = RunWords.plain { "/target$it" }

    @Test
    fun theRunsMapperMapsAWorkingDirectoryOnADriveOrInsideTheDistribution() {
        assertEquals("/mnt/c/work/p", runMapper("C:\\work\\p").toWsl("C:\\work\\p"))
        val inside = "\\\\wsl.localhost\\Ubuntu\\home\\u\\p"
        assertEquals("/home/u/p", runMapper(inside).toWsl(inside))
    }

    @Test
    fun theTargetsPathsAndOptionPathsAreResolvedAndTestNamesAreNot() {
        val paths = RobotCodeRunConfigurationOptions().apply {
            targetKind = RobotRunTargetKind.PATHS
            targetPaths = mutableListOf("/work/p/tests/other.robot")
            outputDir = "/work/p/results"
        }

        assertEquals(
            listOf("-d", "/target/work/p/results", "/target/work/p/tests/other.robot"),
            robotFrameworkArguments(paths, arrayOf(), supportsParseInclude = true, words = prefixed)
        )

        val selection = RobotCodeRunConfigurationOptions().apply {
            targetKind = RobotRunTargetKind.SELECTION
            topLevelSuite = "Project"
            this.selection = mutableListOf(RobotRunSelectionItem().apply {
                kind = "test"
                name = "Project.Tests.Sample.First"
                suite = "Project.Tests.Sample"
                suiteRelSource = "tests/sample.robot"
            })
        }

        assertEquals(
            listOf(
                "-I", "tests/sample.robot", "-N", "Project", "-s", "Project.Tests.Sample",
                "-bl", "Project.Tests.Sample.First"
            ),
            robotFrameworkArguments(selection, arrayOf(), supportsParseInclude = true, words = prefixed)
        )
    }

    @Test
    fun theTargetsPathsBecomePathsInsideTheDistribution() {
        val options = RobotCodeRunConfigurationOptions().apply {
            targetKind = RobotRunTargetKind.PATHS
            targetPaths = mutableListOf("C:\\work\\p\\tests\\other.robot", "tests/sample.robot")
        }

        assertEquals(
            listOf("/mnt/c/work/p/tests/other.robot", "tests/sample.robot"),
            robotFrameworkArguments(options, arrayOf(), true, wslWords(runMapper("C:\\work\\p")))
        )
    }

    // the module's own interpreter may be a local one; the run maps the entries as the IDE shows them
    @Test
    fun theRootEntriesBecomePathsInsideTheRunsDistribution() {
        val merged = mergeRobotOptions(
            RobotCodeProjectConfiguration.ProjectState(), RobotCodeRunConfigurationOptions(),
            roots = listOf("C:/work/p", "C:/work/p/src")
        )

        assertEquals(
            listOf("-P", "/mnt/c/work/p", "-P", "/mnt/c/work/p/src"),
            optionArguments(merged, wslWords(runMapper("C:\\work\\p")))
        )
    }

    @Test
    fun theWorkingDirectoryIsTheUncPathInsideTheDistribution() {
        assertEquals("\\\\wsl.localhost\\Ubuntu\\mnt\\c\\work\\p", runMapper("C:\\work\\p").toUnc("C:\\work\\p"))
        val inside = "\\\\wsl.localhost\\Ubuntu\\home\\u\\p"
        assertEquals(inside, runMapper(inside).toUnc(inside))
    }

    @Test
    fun theDebuggersPathMappingsTakeTheLongestRootOfTheDistributionFirst() {
        val mapper = runMapper("C:\\work\\p")

        assertEquals(listOf("C:\\" to "/mnt/c/", "\\\\wsl.localhost\\Ubuntu\\" to "/"), mapper.rootPairs)
        assertEquals(
            mapOf(
                "pathMappings" to listOf(
                    mapOf("localRoot" to "C:\\", "remoteRoot" to "/mnt/c/"),
                    mapOf("localRoot" to "\\\\wsl.localhost\\Ubuntu\\", "remoteRoot" to "/")
                )
            ),
            attachArguments(mapper.rootPairs)
        )
        assertEquals(mapOf<String, Any>(), attachArguments(listOf()))
    }

    @Test
    fun aFolderShownWithWslDollarKeepsThatPrefixInTheLocalRoot() {
        val mapper = WslPathMapper("Ubuntu", "\\\\wsl$\\", "/mnt/", listOf('C'))

        assertEquals("\\\\wsl$\\Ubuntu\\", mapper.rootPairs.last().first)
    }

    // pydevd reads a breakpoint's file with realpath, which drops the second slash that the root `/` leaves
    @Test
    fun thePythonDebuggerMapsTheFilesOfBothRootsBothWays() {
        val mappings = pythonPathMappings(runMapper("C:\\work\\p").rootPairs)

        assertEquals("//wsl.localhost/Ubuntu/home/u/p/lib.py", mappings.convertToLocal("/home/u/p/lib.py"))
        assertEquals("C:/w/lib.py", mappings.convertToLocal("/mnt/c/w/lib.py"))
        assertEquals(
            "/home/u/p/lib.py",
            mappings.convertToRemote("\\\\wsl.localhost\\Ubuntu\\home\\u\\p\\lib.py").replace(Regex("^/+"), "/")
        )
        assertEquals("/mnt/c/w/lib.py", mappings.convertToRemote("C:\\w\\lib.py"))
    }

    @Test
    fun aFolderShownWithWslDollarKeepsThatPrefixInThePythonSession() {
        val mappings = pythonPathMappings(WslPathMapper("Ubuntu", "\\\\wsl$\\", "/mnt/", listOf('C')).rootPairs)

        assertEquals("//wsl$/Ubuntu/home/u/p/lib.py", mappings.convertToLocal("/home/u/p/lib.py"))
    }

    // a target environment whose binding of [port] the IDE reaches at [endpoint]
    private class ForwardingEnvironment(port: Int, endpoint: HostPort) :
        TargetEnvironment(LocalTargetEnvironmentRequest()) {
        override val targetPortBindings: Map<TargetPortBinding, ResolvedPortBinding> =
            mapOf(TargetPortBinding(null, port) to ResolvedPortBinding(endpoint, HostPort("127.0.0.1", port)))
        override val targetPlatform: TargetPlatform = TargetPlatform.CURRENT

        override fun createProcess(commandLine: TargetedCommandLine, indicator: ProgressIndicator): Process =
            throw UnsupportedOperationException()

        override fun shutdown() {}
    }

    @Test
    fun theDebuggerIsReachedWhereTheTargetForwardsItsPort() {
        val endpoint = HostPort("127.0.0.1", 50123)
        assertEquals(endpoint, debuggerEndpoint(ForwardingEnvironment(6612, endpoint), 6612))

        ServerSocket(0, 1, InetAddress.getLoopbackAddress()).use { forwarded ->
            val environment = ForwardingEnvironment(6612, HostPort("127.0.0.1", forwarded.localPort))
            val handler = NopProcessHandler().apply { startNotify() }

            val socket = runBlocking { connectDebugger(handler, debuggerEndpoint(environment, 6612), 5000, 50) }

            assertNotNull(socket)
            socket?.close()
        }
    }
}
