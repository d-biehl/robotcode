package dev.robotcode.robotcode4ij

import com.intellij.execution.process.ProcessOutput
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.util.concurrent.TimeUnit
import java.util.zip.ZipFile

class RobotCodeWslCheckTest {

    @get:Rule
    val temporaryFolder = TemporaryFolder()

    private var probes = 0

    private var deployments = 0

    private fun answer(python: String, robot: String?): () -> ProcessOutput = {
        probes++
        val robotPart = if (robot != null) ", \"robot\": \"$robot\"" else ", \"robotError\": \"ImportError: no robot\""
        ProcessOutput("{\"python\": \"$python\"$robotPart}\n", "", 0, false, false)
    }

    private val copy = "/home/u/.cache/robotcode/intellij/2.8.0/bundled"

    private val deploy = {
        deployments++
        copy
    }

    @Test
    fun aDistributionThatIsNotInstalledIsNotRun() {
        val state = wslCheckState("Ubuntu", listOf("Debian"), answer("3.12.1", "7.0"), deploy)

        assertEquals(EnvironmentState.Checked(EnvironmentResult.WslDistributionNotInstalled("Ubuntu")), state)
        assertEquals(0, probes)
        assertEquals(0, deployments)
    }

    @Test
    fun anOldPythonInsideWslGivesTheVersionResultAndDeploysNothing() {
        val state = wslCheckState("Ubuntu", listOf("Ubuntu"), answer("3.9.18", "7.0"), deploy)

        assertEquals(EnvironmentState.Checked(EnvironmentResult.PythonTooOld("3.9")), state)
        assertEquals(0, deployments)
    }

    @Test
    fun aFailedDeploymentGivesTheResultAboutTheBundledFiles() {
        val state = wslCheckState("Ubuntu", listOf("Ubuntu"), answer("3.12.1", "7.0"), { null })

        assertEquals(EnvironmentState.Checked(EnvironmentResult.WslBundledFilesNotCopied("Ubuntu")), state)
    }

    @Test
    fun aUsableInterpreterIsProbedAndThenDeployed() {
        val state = wslCheckState("Ubuntu", listOf("ubuntu"), answer("3.12.1", "7.0"), deploy)

        assertEquals(EnvironmentState.Checked(EnvironmentResult.Usable), state)
        assertEquals(1, probes)
        assertEquals(1, deployments)
    }

    @Test
    fun theDeploymentPathIsReadFromTheSnippetsLastLine() {
        val printed = ProcessOutput("noise\n{\"bundled\": \"$copy\"}\n", "", 0, false, false)

        assertEquals(copy, deployedPath(printed))
        assertNull(deployedPath(ProcessOutput("{\"bundled\": \"$copy\"}\n", "", 1, false, false)))
        assertNull(deployedPath(ProcessOutput("", "", 0, true, false)))
        assertNull(deployedPath(ProcessOutput("Traceback\n", "", 0, false, false)))
    }

    private fun bundledSource(): File {
        val source = temporaryFolder.newFolder("source")
        source.resolve("tool/robotcode").mkdirs()
        source.resolve("tool/robotcode/__main__.py").writeText("print('hi')\n")
        source.resolve("libs/robotcode/core").mkdirs()
        source.resolve("libs/robotcode/core/__version__.py").writeText("__version__ = \"2.8.0\"\n")
        return source
    }

    @Test
    fun thePackedZipFileHoldsTheFilesWithTheirRelativePaths() {
        val zip = temporaryFolder.root.resolve("system/bundled-2.8.0.zip")

        packFolder(bundledSource().toPath(), zip.toPath())

        val names = ZipFile(zip).use { file -> file.entries().toList().map { it.name } }
        assertEquals(listOf("libs/robotcode/core/__version__.py", "tool/robotcode/__main__.py"), names)
        assertEquals(listOf("bundled-2.8.0.zip"), zip.parentFile.list()?.toList())
    }

    private val python: String? by lazy {
        listOf("python3", "python").firstOrNull { name ->
            runCatching {
                val process = ProcessBuilder(name, "-c", "import sys; assert sys.version_info >= (3,)").start()
                process.waitFor(30, TimeUnit.SECONDS) && process.exitValue() == 0
            }.getOrDefault(false)
        }
    }

    // from a file, because Windows command lines from ProcessBuilder do not quote the snippet's quotes
    private fun deploy(zip: File, root: File, version: String): String {
        val script = temporaryFolder.root.resolve("deploy.py").apply { writeText(DEPLOY_SNIPPET) }
        val process = ProcessBuilder(python, script.path, zip.path, root.path, version).redirectErrorStream(true).start()
        val output = process.inputStream.bufferedReader().readText()
        assertTrue(process.waitFor(30, TimeUnit.SECONDS))
        assertEquals(output, 0, process.exitValue())
        return deployedPath(ProcessOutput(output, "", 0, false, false))!!
    }

    // runs the snippet with the local Python, as the distribution runs it
    @Test
    fun theDeploymentSnippetExtractsOncePerVersionAndRemovesOtherVersions() {
        assumeTrue("needs a local Python 3", python != null)
        val zip = temporaryFolder.root.resolve("bundled.zip")
        packFolder(bundledSource().toPath(), zip.toPath())
        val root = temporaryFolder.newFolder("intellij")
        root.resolve("2.7.0/bundled/tool").mkdirs()

        val copy = File(deploy(zip, root, "2.8.0"))

        assertEquals(root.resolve("2.8.0/bundled").canonicalFile, copy.canonicalFile)
        assertTrue(copy.resolve("tool/robotcode/__main__.py").isFile)
        assertTrue(root.resolve("2.8.0/bundled.deployed").isFile)
        assertEquals(listOf("2.8.0"), root.list()?.toList())

        copy.resolve("written-by-python.pyc").writeText("x")
        deploy(zip, root, "2.8.0")

        assertTrue(copy.resolve("written-by-python.pyc").isFile)
    }

    @Test
    fun aCopyWithoutItsMarkerIsExtractedAgain() {
        assumeTrue("needs a local Python 3", python != null)
        val zip = temporaryFolder.root.resolve("bundled.zip")
        packFolder(bundledSource().toPath(), zip.toPath())
        val root = temporaryFolder.newFolder("intellij")
        root.resolve("2.8.0/bundled").mkdirs()
        root.resolve("2.8.0/bundled.partial/half").mkdirs()

        val copy = File(deploy(zip, root, "2.8.0"))

        assertTrue(copy.resolve("tool/robotcode/__main__.py").isFile)
        assertEquals(listOf("bundled", "bundled.deployed"), root.resolve("2.8.0").list()?.sorted())
    }
}
