package dev.robotcode.robotcode4ij.lsp

import com.intellij.openapi.application.WriteAction
import com.intellij.openapi.module.Module
import com.intellij.openapi.project.getProjectDataPath
import com.intellij.openapi.projectRoots.ProjectJdkTable
import com.intellij.openapi.projectRoots.Sdk
import com.intellij.openapi.roots.ModuleRootModificationUtil
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.testFramework.HeavyPlatformTestCase
import com.intellij.testFramework.PsiTestUtil
import com.jetbrains.python.sdk.PythonSdkType
import dev.robotcode.robotcode4ij.EnvironmentResult
import dev.robotcode.robotcode4ij.EnvironmentState
import dev.robotcode.robotcode4ij.configuration.RobotCodeServerSettingsMapper
import dev.robotcode.robotcode4ij.robotCodeEnvironment
import java.io.File
import java.net.URI
import kotlin.io.path.Path

/** The language server of a module: what it gets at start, with real modules. */
class RobotCodeLanguageServerModulesTest : HeavyPlatformTestCase() {

    private val environment get() = project.robotCodeEnvironment

    override fun setUp() {
        super.setUp()
        environment.resetForTests()
    }

    override fun tearDown() {
        try {
            environment.resetForTests()
        } finally {
            super.tearDown()
        }
    }

    // a module with an SDK of its own and the folder [name] as content root, with a source root `src`
    private fun module(name: String): Pair<Module, File> {
        val sdk: Sdk = ProjectJdkTable.getInstance().createSdk("python-$name", PythonSdkType.getInstance())
        val modificator = sdk.sdkModificator
        modificator.homePath = "/robotcode-test/$name/bin/python"
        WriteAction.run<Throwable> {
            modificator.commitChanges()
            ProjectJdkTable.getInstance().addJdk(sdk, testRootDisposable)
        }
        val folder = File(createTempDirectory(), name).apply { File(this, "src").mkdirs() }
        val module = createModule(name)
        ModuleRootModificationUtil.setModuleSdk(module, sdk)
        val lfs = LocalFileSystem.getInstance()
        PsiTestUtil.addContentRoot(module, lfs.refreshAndFindFileByIoFile(folder)!!)
        PsiTestUtil.addSourceRoot(module, lfs.refreshAndFindFileByIoFile(File(folder, "src"))!!)
        environment.checks.setState(environment.interpreterOf(module), EnvironmentState.Checked(EnvironmentResult.Usable))
        return module to folder
    }

    private fun canonical(paths: Iterable<String>) = paths.map { File(it).canonicalPath }

    fun testTheServerOfAModuleGetsItsInterpreterFolderStorageAndRoots() {
        val (a, folderA) = module("a")
        val (b, folderB) = module("b")

        val commandLine = project.languageServerCommandLine("4711", b)
        val options = RobotCodeLanguageServer(project, b).getInitializationOptions(null) as com.google.gson.JsonObject
        val optionsOfA = RobotCodeLanguageServer(project, a).getInitializationOptions(null) as com.google.gson.JsonObject

        assertEquals("/robotcode-test/b/bin/python", commandLine.exePath)
        assertEquals(folderB.canonicalPath, File(commandLine.workDirectory.path).canonicalPath)
        assertEquals(
            project.getProjectDataPath("robotcode").resolve(RobotCodeServerSettingsMapper.storageFolderName("b")),
            Path(URI(options["storageUri"].asString).path)
        )
        assertFalse(options["storageUri"].asString == optionsOfA["storageUri"].asString)
        assertEquals(
            canonical(listOf(folderB.path, File(folderB, "src").path)),
            canonical(options.getAsJsonArray("pythonPath").map { it.asString })
        )
        assertEquals(
            canonical(listOf(folderA.path, File(folderA, "src").path)),
            canonical(optionsOfA.getAsJsonArray("pythonPath").map { it.asString })
        )
    }

    fun testTheSettingsTreeOfAModuleCarriesItsRoots() {
        module("a")
        val (b, folderB) = module("b")

        val pythonPath = RobotCodeServerSettingsMapper.toJsonTree(project, b)
            .getAsJsonObject("robotcode").getAsJsonObject("robot").getAsJsonArray("pythonPath").map { it.asString }

        assertEquals(canonical(listOf(folderB.path, File(folderB, "src").path)), canonical(pythonPath))
    }

    fun testTheServerOfTheWholeProjectKeepsTheProjectsStorageFolder() {
        module("a")

        val options = RobotCodeLanguageServer(project).getInitializationOptions(null) as com.google.gson.JsonObject

        assertEquals(project.getProjectDataPath("robotcode"), Path(URI(options["storageUri"].asString).path))
    }

    fun testAModuleNameBecomesAFolderName() {
        val name = RobotCodeServerSettingsMapper::storageFolderName
        assertTrue(name("my module.web-1"), name("my module.web-1").matches(Regex("my_module\\.web-1-[0-9a-f]{8}")))
        assertTrue(name("a/b:c"), name("a/b:c").startsWith("a_b_c-"))
        // names that become the same folder name, also only in case, keep different folders
        assertFalse(name("shop tests") == name("shop_tests"))
        assertFalse(name("Shop").equals(name("shop"), ignoreCase = true))
        assertEquals(name("shop"), name("shop"))
    }
}
