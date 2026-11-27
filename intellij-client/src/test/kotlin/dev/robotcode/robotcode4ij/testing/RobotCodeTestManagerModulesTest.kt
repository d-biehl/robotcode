package dev.robotcode.robotcode4ij.testing

import com.intellij.execution.configurations.RuntimeConfigurationWarning
import com.intellij.execution.configurations.runConfigurationType
import com.intellij.openapi.application.WriteAction
import com.intellij.openapi.module.Module
import com.intellij.openapi.projectRoots.ProjectJdkTable
import com.intellij.openapi.projectRoots.Sdk
import com.intellij.openapi.roots.ModuleRootModificationUtil
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.testFramework.HeavyPlatformTestCase
import com.intellij.testFramework.PlatformTestUtil
import com.intellij.testFramework.PsiTestUtil
import com.jetbrains.python.sdk.PythonSdkType
import dev.robotcode.robotcode4ij.EnvironmentResult
import dev.robotcode.robotcode4ij.EnvironmentState
import dev.robotcode.robotcode4ij.configuration.ProfileInfo
import dev.robotcode.robotcode4ij.configuration.ProfileList
import dev.robotcode.robotcode4ij.configuration.RobotCodePersonalConfiguration
import dev.robotcode.robotcode4ij.configuration.RobotCodeProjectConfiguration
import dev.robotcode.robotcode4ij.configuration.profileListCacheOf
import dev.robotcode.robotcode4ij.configuration.selectionCheck
import dev.robotcode.robotcode4ij.decideRestart
import dev.robotcode.robotcode4ij.discoverySnapshot
import dev.robotcode.robotcode4ij.execution.RobotCodeConfigurationType
import dev.robotcode.robotcode4ij.execution.RobotCodeRunConfiguration
import dev.robotcode.robotcode4ij.execution.RobotRunProfilesKind
import dev.robotcode.robotcode4ij.robotCodeEnvironment
import org.junit.Assert
import java.io.File

/**
 * Discovery, its failures and the profile selections in a project with the modules `a` and `b`, each a Robot Framework
 * project of its own with its interpreter, folder and `robot.toml`.
 */
class RobotCodeTestManagerModulesTest : HeavyPlatformTestCase() {

    private val environment get() = project.robotCodeEnvironment
    private val manager get() = project.testManger
    private val usable = EnvironmentState.Checked(EnvironmentResult.Usable)

    private lateinit var a: Module
    private lateinit var b: Module
    private lateinit var suiteA: VirtualFile
    private lateinit var suiteB: VirtualFile

    private fun sdk(name: String): Sdk {
        val sdk = ProjectJdkTable.getInstance().createSdk(name, PythonSdkType.getInstance())
        val modificator = sdk.sdkModificator
        modificator.homePath = "/robotcode-test/$name/bin/python"
        WriteAction.run<Throwable> {
            modificator.commitChanges()
            ProjectJdkTable.getInstance().addJdk(sdk, testRootDisposable)
        }
        return sdk
    }

    // a module with its SDK and the folder [name] as content root, with a robot.toml and a suite
    private fun module(name: String): Pair<Module, VirtualFile> {
        val folder = File(createTempDirectory(), name).apply { mkdirs() }
        File(folder, "robot.toml").writeText("paths = [\"tests\"]\n")
        val suite = File(folder, "tests/$name.robot").apply { parentFile.mkdirs() }
        suite.writeText("*** Test Cases ***\nFirst\n    No Operation\n")
        val module = createModule(name)
        ModuleRootModificationUtil.setModuleSdk(module, sdk("python-$name"))
        val lfs = LocalFileSystem.getInstance()
        PsiTestUtil.addContentRoot(module, lfs.refreshAndFindFileByIoFile(folder)!!)
        environment.checks.setState(environment.interpreterOf(module), usable)
        return module to lfs.refreshAndFindFileByIoFile(suite)!!
    }

    override fun setUp() {
        super.setUp()
        module("a").let { (module, suite) -> a = module; suiteA = suite }
        module("b").let { (module, suite) -> b = module; suiteB = suite }
    }

    override fun tearDown() {
        try {
            manager.clearTestItems()
            environment.resetForTests()
        } finally {
            super.tearDown()
        }
    }

    private fun suiteItem(file: VirtualFile) = RobotCodeTestItem(
        type = "suite", id = file.path, name = file.nameWithoutExtension, longname = file.nameWithoutExtension,
        uri = file.uri, source = file.path
    )

    private fun folderOf(module: Module) = File(File(suiteOf(module).path).parentFile.parentFile.path).canonicalPath

    private fun suiteOf(module: Module) = if (module == a) suiteA else suiteB

    fun testTheFullDiscoveryOfAModuleRunsWithItsInterpreterInItsFolder() {
        for (module in listOf(a, b)) {
            val commandLine = project.fullDiscoveryCommandLine(module)

            assertEquals("/robotcode-test/python-${module.name}/bin/python", commandLine.exePath)
            assertEquals(folderOf(module), File(commandLine.workDirectory.path).canonicalPath)
        }
    }

    fun testTheItemsOfAFileAreOnlyInTheModelOfItsModule() {
        manager.setTestItemsForTests(arrayOf(suiteItem(suiteA)), a)
        manager.setTestItemsForTests(arrayOf(suiteItem(suiteB)), b)

        assertNotNull(manager.findTestItem(manager.testItemsOf(b), suiteB.uri))
        assertNull(manager.findTestItem(manager.testItemsOf(a), suiteB.uri))
        assertNotNull(manager.findTestItem(suiteB.uri))
        assertEquals(2, manager.testItems.size)
    }

    // the discovery of an outer module also finds the files of a module nested in its folder
    fun testTheItemsOfAFileComeFromTheModelOfItsInnerModule() {
        val outerFolder = File(createTempDirectory(), "outer").apply { mkdirs() }
        val suite = File(outerFolder, "inner/tests/s.robot").apply { parentFile.mkdirs() }
        suite.writeText("*** Test Cases ***\nFirst\n    No Operation\n")
        val lfs = LocalFileSystem.getInstance()
        val outer = createModule("outer")
        PsiTestUtil.addContentRoot(outer, lfs.refreshAndFindFileByIoFile(outerFolder)!!)
        val inner = createModule("inner")
        PsiTestUtil.addContentRoot(inner, lfs.refreshAndFindFileByIoFile(File(outerFolder, "inner"))!!)
        val file = lfs.refreshAndFindFileByIoFile(suite)!!
        fun item(longname: String) = RobotCodeTestItem(
            type = "suite", id = longname, name = "S", longname = longname, uri = file.uri, source = file.path
        )
        manager.setTestItemsForTests(arrayOf(item("Outer.Inner.Tests.S")), outer)
        manager.setTestItemsForTests(arrayOf(item("Inner.Tests.S")), inner)

        assertEquals("Inner.Tests.S", manager.findTestItem(file.uri)?.longname)
    }

    fun testAnUnusableInterpreterClearsOnlyTheModelOfItsModule() {
        manager.setTestItemsForTests(arrayOf(suiteItem(suiteA)), a)
        manager.setTestItemsForTests(arrayOf(suiteItem(suiteB)), b)

        RobotCodeTestManagerEnvironmentListener(project)
            .stateChanged(environment.interpreterOf(b), EnvironmentState.Checked(EnvironmentResult.RobotNotInstalled))

        assertEmpty(manager.testItemsOf(b))
        assertEquals(1, manager.testItemsOf(a).size)
    }

    fun testANewInterpreterChangesOnlyTheDiscoveryOfItsModule() {
        val oldA = project.discoverySnapshot(a)
        val oldB = project.discoverySnapshot(b)

        ModuleRootModificationUtil.setModuleSdk(b, sdk("python-b2"))

        // the watcher of the workspace model checks the new interpreter again meanwhile, so it counts as usable anew
        PlatformTestUtil.waitWithEventsDispatching("the discovery of b did not change", {
            environment.checks.setState(environment.interpreterOf(b), usable)
            decideRestart(null, null, oldB, project.discoverySnapshot(b)).discovery
        }, 10)
        assertFalse(decideRestart(null, null, oldA, project.discoverySnapshot(a)).discovery)
    }

    fun testASettingThatDiscoveryUsesChangesTheDiscoveryOfEveryModule() {
        val oldA = project.discoverySnapshot(a)
        val oldB = project.discoverySnapshot(b)
        val settings = RobotCodeProjectConfiguration.getInstance(project)

        settings.robotPythonPath = mutableListOf("libs")

        assertTrue(decideRestart(null, null, oldA, project.discoverySnapshot(a)).discovery)
        assertTrue(decideRestart(null, null, oldB, project.discoverySnapshot(b)).discovery)
    }

    fun testAFailedDiscoveryIsReportedForItsModule() {
        manager.reportFailure("Error: Invalid TOML file", module = b)
        val ofB = manager.failureNotificationOf(b)!!

        assertTrue(ofB.title, ofB.title.contains("module b"))
        assertTrue(ofB.actions.any { it.templatePresentation.text == "Open robot.toml" })

        manager.reportFailure("Error: something else", module = a)

        assertFalse(ofB.isExpired)
        assertNotSame(ofB, manager.failureNotificationOf(a))
        ofB.expire()
        manager.failureNotificationOf(a)?.expire()
    }

    fun testAProfileThatOnlyOneModuleDefinesIsReportedForTheOther() {
        val settings = RobotCodePersonalConfiguration.getInstance(project)
        settings.setProfiles("a", listOf("dev"))
        settings.setProfiles("b", listOf("dev"))

        project.selectionCheck.report(b, listOf("dev"))
        val ofB = project.selectionCheck.notificationOf(b)!!

        assertTrue(ofB.content, ofB.content.contains("module b"))
        assertNull(project.selectionCheck.notificationOf(a))
        ofB.expire()
    }

    private fun configurationOf(module: Module): RobotCodeRunConfiguration {
        val factory = runConfigurationType<RobotCodeConfigurationType>().configurationFactories.first()
        return RobotCodeRunConfiguration(project, factory).also { it.module = module }
    }

    fun testModuleSelectionIsTheSelectionOfTheConfigurationsModule() {
        val settings = RobotCodePersonalConfiguration.getInstance(project)
        settings.setProfiles("a", listOf("dev"))
        settings.setProfiles("b", listOf("ci"))

        assertEquals(listOf("dev"), configurationOf(a).runProfiles())
        assertEquals(listOf("ci"), configurationOf(b).runProfiles())
    }

    fun testTheWarningForProfilesThatNoLongerExistChecksTheListOfTheModule() {
        project.profileListCacheOf(a)!!.store(ProfileList(listOf(ProfileInfo("dev"))))
        project.profileListCacheOf(b)!!.store(ProfileList(listOf(ProfileInfo("ci"))))
        val custom = { module: Module ->
            configurationOf(module).apply {
                options.profilesKind = RobotRunProfilesKind.CUSTOM
                options.profiles = mutableListOf("dev")
            }
        }
        environment.checks.setState(environment.interpreterOf(a), usable)

        val ofB = Assert.assertThrows(RuntimeConfigurationWarning::class.java) { custom(b).checkConfiguration() }

        assertTrue(ofB.localizedMessage, ofB.localizedMessage.contains("dev"))
        custom(a).checkConfiguration()
    }
}
