package dev.robotcode.robotcode4ij

import com.intellij.openapi.application.WriteAction
import com.intellij.openapi.fileEditor.FileEditorManager
import com.intellij.openapi.module.Module
import com.intellij.openapi.module.ModuleManager
import com.intellij.openapi.projectRoots.ProjectJdkTable
import com.intellij.openapi.projectRoots.Sdk
import com.intellij.openapi.roots.ModuleRootModificationUtil
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.testFramework.HeavyPlatformTestCase
import com.intellij.testFramework.PsiTestUtil
import com.intellij.ui.EditorNotificationPanel
import com.jetbrains.python.sdk.PythonSdkType
import dev.robotcode.robotcode4ij.configuration.RobotCodePersonalConfiguration
import dev.robotcode.robotcode4ij.configuration.RobotCodeProjectConfiguration
import dev.robotcode.robotcode4ij.editor.EditorNotificationProvider
import dev.robotcode.robotcode4ij.editor.bannerText
import java.io.File

/** The interpreter and its state per module, which the light test fixture with its single module cannot have. */
class RobotCodeEnvironmentModulesTest : HeavyPlatformTestCase() {

    private val environment get() = project.robotCodeEnvironment
    private val usable = EnvironmentState.Checked(EnvironmentResult.Usable)
    private val tooOld = EnvironmentState.Checked(EnvironmentResult.PythonTooOld("3.9"))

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

    private fun pythonSdk(name: String): Sdk {
        val sdk = ProjectJdkTable.getInstance().createSdk(name, PythonSdkType.getInstance())
        val modificator = sdk.sdkModificator
        modificator.homePath = "/robotcode-test/$name/bin/python"
        WriteAction.run<Throwable> {
            modificator.commitChanges()
            ProjectJdkTable.getInstance().addJdk(sdk, testRootDisposable)
        }
        return sdk
    }

    private fun moduleWith(name: String, sdk: Sdk): Module {
        return createModule(name).also { ModuleRootModificationUtil.setModuleSdk(it, sdk) }
    }

    fun testEachModuleHasTheStateOfItsOwnInterpreter() {
        val a = moduleWith("a", pythonSdk("python-a"))
        val b = moduleWith("b", pythonSdk("python-b"))
        environment.checks.setState(environment.interpreterOf(a), usable)
        environment.checks.setState(environment.interpreterOf(b), tooOld)

        assertEquals(PythonInterpreter(InterpreterKind.LOCAL, "python-a", "/robotcode-test/python-a/bin/python"),
            environment.interpreterOf(a))
        assertEquals(usable, environment.stateOf(a))
        assertEquals(tooOld, environment.stateOf(b))
    }

    fun testModulesWithOneInterpreterShareItsState() {
        val shared = pythonSdk("python-shared")
        val a = moduleWith("a", shared)
        val c = moduleWith("c", shared)

        environment.checks.setState(environment.interpreterOf(a), tooOld)

        assertEquals(environment.interpreterOf(a), environment.interpreterOf(c))
        assertEquals(tooOld, environment.stateOf(c))
    }

    fun testModuleWithoutAnInterpreter() {
        val none = createModule("none")
        ModuleRootModificationUtil.setModuleSdk(none, null)

        assertEquals(InterpreterKind.NONE, environment.interpreterOf(none).kind)
    }

    // a module with its SDK and the folder [name] below a temporary folder as content root, with a source root `src`
    private fun moduleWithFolder(name: String, sdk: Sdk): Pair<Module, File> {
        val folder = File(createTempDirectory(), name).apply { File(this, "src").mkdirs() }
        val module = moduleWith(name, sdk)
        val lfs = LocalFileSystem.getInstance()
        PsiTestUtil.addContentRoot(module, lfs.refreshAndFindFileByIoFile(folder)!!)
        PsiTestUtil.addSourceRoot(module, lfs.refreshAndFindFileByIoFile(File(folder, "src"))!!)
        return module to folder
    }

    fun testTheCommandLineOfAModuleHasItsInterpreterAndFolder() {
        val (a, _) = moduleWithFolder("a", pythonSdk("python-a"))
        val (b, folderB) = moduleWithFolder("b", pythonSdk("python-b"))
        environment.checks.setState(environment.interpreterOf(a), usable)
        environment.checks.setState(environment.interpreterOf(b), usable)

        val ofB = project.buildRobotCodeCommandLine(arrayOf("language-server"), module = b)

        assertEquals("/robotcode-test/python-b/bin/python", ofB.exePath)
        assertEquals(File(folderB.path).canonicalPath, File(ofB.workDirectory.path).canonicalPath)
    }

    fun testTheCommandLineOfAModuleHasItsProfiles() {
        val (a, _) = moduleWithFolder("a", pythonSdk("python-a"))
        val (b, _) = moduleWithFolder("b", pythonSdk("python-b"))
        environment.checks.setState(environment.interpreterOf(a), usable)
        environment.checks.setState(environment.interpreterOf(b), usable)
        val settings = RobotCodePersonalConfiguration.getInstance(project)
        settings.setProfiles("a", listOf("dev"))
        settings.setProfiles("b", listOf("ci"))

        val ofA = project.buildRobotCodeCommandLine(arrayOf("discover"), module = a).parametersList.list
        val ofB = project.buildRobotCodeCommandLine(arrayOf("discover"), module = b).parametersList.list

        assertTrue(ofA.toString(), listOf("-p", "dev") in ofA.windowed(2) && "ci" !in ofA)
        assertTrue(ofB.toString(), listOf("-p", "ci") in ofB.windowed(2) && "dev" !in ofB)
    }

    fun testARenamedModuleKeepsItsProfileSelection() {
        val (b, _) = moduleWithFolder("b", pythonSdk("python-b"))
        val settings = RobotCodePersonalConfiguration.getInstance(project)
        settings.setProfiles("b", listOf("ci"))
        environment.resetForTests()

        WriteAction.run<Throwable> {
            val model = ModuleManager.getInstance(project).getModifiableModel()
            model.renameModule(b, "b2")
            model.commit()
        }
        // the startup activity's watcher of the workspace model may see the change first
        environment.workspaceChanged(emptyList())

        assertEquals(listOf("ci"), settings.profilesOf("b2"))
    }

    fun testTheRootsOfAModule() {
        val (a, folderA) = moduleWithFolder("a", pythonSdk("python-a"))
        val (b, folderB) = moduleWithFolder("b", pythonSdk("python-b"))
        val state = RobotCodeProjectConfiguration.ProjectState()

        fun canonical(paths: List<String>) = paths.map { File(it).canonicalPath }

        assertEquals(canonical(listOf(folderB.path, File(folderB, "src").path)),
            canonical(project.rootPythonPath(state, b)))
        assertEquals(canonical(listOf(folderA.path, File(folderA, "src").path)),
            canonical(project.rootPythonPath(state, a)))
    }

    private fun bannerFor(file: com.intellij.openapi.vfs.VirtualFile): EditorNotificationPanel? {
        val editor = FileEditorManager.getInstance(project).openFile(file, false).first()
        val data = EditorNotificationProvider().collectNotificationData(project, file)
        return data?.apply(editor) as EditorNotificationPanel?
    }

    fun testTheBannerFollowsTheInterpreterOfTheFilesModule() {
        val (a, folderA) = moduleWithFolder("a", pythonSdk("python-a"))
        val (b, folderB) = moduleWithFolder("b", pythonSdk("python-b"))
        val notInstalled = EnvironmentState.Checked(EnvironmentResult.RobotNotInstalled)
        environment.checks.setState(environment.interpreterOf(a), usable)
        environment.checks.setState(environment.interpreterOf(b), notInstalled)
        val lfs = LocalFileSystem.getInstance()
        val suiteA = File(folderA, "a.robot").apply { writeText("*** Test Cases ***\nFirst\n") }
        val suiteB = File(folderB, "b.robot").apply { writeText("*** Test Cases ***\nFirst\n") }

        assertNull(bannerFor(lfs.refreshAndFindFileByIoFile(suiteA)!!))
        val text = bannerFor(lfs.refreshAndFindFileByIoFile(suiteB)!!)?.text
        assertEquals(bannerText(notInstalled, InterpreterOwner.Module("b")), text)
        assertTrue(text, text!!.contains("Robot Framework is not installed in the Python interpreter of the module b."))
    }
}
