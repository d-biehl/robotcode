package dev.robotcode.robotcode4ij.configuration

import com.intellij.openapi.module.Module
import com.intellij.openapi.progress.runBlockingMaybeCancellable
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.testFramework.HeavyPlatformTestCase
import com.intellij.testFramework.IndexingTestUtil
import com.intellij.testFramework.PlatformTestUtil
import com.intellij.testFramework.PsiTestUtil
import com.intellij.util.ui.UIUtil
import dev.robotcode.robotcode4ij.RobotCodeBundle
import dev.robotcode.robotcode4ij.detectRobotModules
import dev.robotcode.robotcode4ij.robotModules
import java.io.File
import javax.swing.JLabel

/** The "Profiles" rows of the "General" page, one for each module with Robot Framework files. */
class RobotCodeGeneralPageModulesTest : HeavyPlatformTestCase() {

    private val configurables = mutableListOf<RobotCodeGeneralConfigurable>()

    override fun tearDown() {
        try {
            configurables.forEach { it.disposeUIResources() }
        } catch (e: Throwable) {
            addSuppressedException(e)
        } finally {
            super.tearDown()
        }
    }

    // a module with the folder [name] as content root, which holds a suite, and that suite
    private fun robotModule(name: String): Pair<Module, VirtualFile> {
        val folder = File(createTempDirectory(), name).apply { mkdirs() }
        val suite = File(folder, "suite.robot").apply { writeText("*** Test Cases ***\nFirst\n    No Operation\n") }
        val lfs = LocalFileSystem.getInstance()
        val module = createModule(name)
        PsiTestUtil.addContentRoot(module, lfs.refreshAndFindFileByIoFile(folder)!!)
        return module to lfs.refreshAndFindFileByIoFile(suite)!!
    }

    // the texts of the page's labels
    private fun labels(): List<String> {
        val configurable = RobotCodeGeneralConfigurable(project).also { configurables += it }
        val panel = configurable.createComponent()
        configurable.reset()
        return UIUtil.uiTraverser(panel).filterIsInstance<JLabel>().map { it.text.orEmpty() }.toList()
    }

    fun testEachModuleWithRobotFrameworkFilesHasItsOwnSelection() {
        robotModule("a")
        robotModule("b")
        IndexingTestUtil.waitUntilIndexesAreReady(project)
        // as the language server manager finds them when the project opens
        runBlockingMaybeCancellable { project.detectRobotModules() }
        RobotCodePersonalConfiguration.getInstance(project).setProfiles("b", listOf("ci"))

        val labels = labels()

        assertContainsElements(
            labels,
            RobotCodeBundle.message("settings.general.profilesOfModule", "a"),
            RobotCodeBundle.message("settings.general.profilesOfModule", "b"),
            RobotCodeBundle.message("settings.general.profiles.default"),
            "ci"
        )
        // the default module of the test project has no Robot Framework files
        assertDoesntContain(labels, RobotCodeBundle.message("settings.general.profilesOfModule", module.name))
    }

    // the search starts on its own, also when nothing else has started it, such as the opening of the project
    fun testTheModulesWithRobotFrameworkFilesAreFoundOnTheirOwn() {
        val (a, _) = robotModule("a")
        val (b, _) = robotModule("b")
        IndexingTestUtil.waitUntilIndexesAreReady(project)

        PlatformTestUtil.waitWithEventsDispatching(
            "the modules with Robot Framework files were not looked for", { project.robotModules().size == 2 }, 10
        )
        assertSameElements(project.robotModules(), a, b)
    }

    fun testSelectConfigurationProfilesOffersTheModuleOfTheSelectedFileFirst() {
        val (a, _) = robotModule("a")
        val (b, suiteB) = robotModule("b")
        IndexingTestUtil.waitUntilIndexesAreReady(project)
        // as the language server manager finds them when the project opens
        runBlockingMaybeCancellable { project.detectRobotModules() }

        assertEquals(listOf(b, a), project.profileModuleChoice(suiteB))
        assertSameElements(project.profileModuleChoice(null), a, b)
    }
}
