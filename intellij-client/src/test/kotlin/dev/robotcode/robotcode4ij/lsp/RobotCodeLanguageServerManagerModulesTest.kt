package dev.robotcode.robotcode4ij.lsp

import com.intellij.openapi.application.WriteAction
import com.intellij.openapi.module.Module
import com.intellij.openapi.module.ModuleManager
import com.intellij.openapi.projectRoots.ProjectJdkTable
import com.intellij.openapi.projectRoots.Sdk
import com.intellij.openapi.roots.ModuleRootManager
import com.intellij.openapi.roots.ModuleRootModificationUtil
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.testFramework.HeavyPlatformTestCase
import com.intellij.testFramework.IndexingTestUtil
import com.intellij.testFramework.PlatformTestUtil
import com.intellij.testFramework.PsiTestUtil
import com.intellij.testFramework.StartupActivityTestUtil
import com.jetbrains.python.sdk.PythonSdkType
import com.redhat.devtools.lsp4ij.ServerStatus
import dev.robotcode.robotcode4ij.EnvironmentResult
import dev.robotcode.robotcode4ij.EnvironmentState
import dev.robotcode.robotcode4ij.configuration.RobotCodePersonalConfiguration
import dev.robotcode.robotcode4ij.configuration.RobotCodeProjectConfiguration
import dev.robotcode.robotcode4ij.editor.robotCodeWidgetContent
import dev.robotcode.robotcode4ij.publishRobotCodeSettingsChanged
import dev.robotcode.robotcode4ij.pythonInterpreterOf
import dev.robotcode.robotcode4ij.recordServerSnapshot
import dev.robotcode.robotcode4ij.restartDecisions
import dev.robotcode.robotcode4ij.robotCodeEnvironment
import org.eclipse.lsp4j.WorkspaceFolder
import java.io.File
import java.lang.reflect.Proxy
import java.util.Collections
import java.util.concurrent.CompletableFuture

/** The language server manager with one instance per module, which records what it asks LSP4IJ to do. */
class RobotCodeLanguageServerManagerModulesTest : HeavyPlatformTestCase() {

    private val environment get() = project.robotCodeEnvironment
    private val manager get() = project.langServerManager
    private val usable = EnvironmentState.Checked(EnvironmentResult.Usable)
    private val notInstalled = EnvironmentState.Checked(EnvironmentResult.RobotNotInstalled)

    // what the manager asked for, as "start a", "stop b" or "stop all"
    private val calls: MutableList<String> = Collections.synchronizedList(mutableListOf())
    private val running: MutableSet<String> = Collections.synchronizedSet(mutableSetOf())
    private lateinit var original: InstanceOperations

    override fun setUp() {
        super.setUp()
        environment.resetForTests()
        original = manager.operations
        manager.operations = object : InstanceOperations {
            override fun start(root: WorkspaceFolder) {
                calls.add("start ${root.name}")
                running.add(root.name)
            }

            override fun stop(root: WorkspaceFolder) {
                calls.add("stop ${root.name}")
                running.remove(root.name)
            }

            override fun stopAll() {
                calls.add("stop all")
                running.clear()
            }

            override fun status(root: WorkspaceFolder): ServerStatus {
                return if (root.name in running) ServerStatus.started else ServerStatus.none
            }
        }
    }

    override fun tearDown() {
        try {
            manager.operations = original
            manager.allowStart()
            environment.resetForTests()
        } finally {
            super.tearDown()
        }
    }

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

    // A module with its own SDK and the folder [name] as content root, holding [files]. RobotCode takes it in in the
    // background: the startup activity starts RobotCode once the indexes find the Robot Framework files, and the
    // watcher of the workspace model follows the module. Both may check its interpreter, whose result would replace a
    // state that a test sets, so the module is taken in here and those checks end first.
    private fun module(name: String, sdk: Sdk, vararg files: String): Module {
        val folder = File(createTempDirectory(), name).apply { mkdirs() }
        files.forEach { File(folder, it).apply { parentFile.mkdirs() }.writeText("*** Test Cases ***\nFirst\n") }
        val module = createModule(name)
        ModuleRootModificationUtil.setModuleSdk(module, sdk)
        PsiTestUtil.addContentRoot(module, LocalFileSystem.getInstance().refreshAndFindFileByIoFile(folder)!!)
        environment.workspaceChanged(emptyList())
        IndexingTestUtil.waitUntilIndexesAreReady(project)
        StartupActivityTestUtil.waitForProjectActivitiesToComplete(project)
        PlatformTestUtil.waitWithEventsDispatching(
            "the check of the interpreter of $name did not end",
            { environment.checks.running(environment.interpreterOf(module)) == null }, 10
        )
        return module
    }

    private fun waitForCalls(count: Int) {
        PlatformTestUtil.waitWithEventsDispatching("expected $count calls, got $calls", { calls.size >= count }, 10)
    }

    fun testOnlyTheModulesWithRobotFilesStart() {
        val a = module("a", sdk("python-a"), "tests/a.robot")
        val web = module("web", sdk("python-web"), "main.py")
        environment.checks.setState(environment.interpreterOf(a), usable)
        environment.checks.setState(environment.interpreterOf(web), usable)
        IndexingTestUtil.waitUntilIndexesAreReady(project)

        manager.start()
        waitForCalls(1)

        assertTrue("start a" in calls)
        assertFalse("start web" in calls)
    }

    fun testAModuleWithoutAResultIsCheckedInsteadOfStarted() {
        val a = module("a", sdk("python-a"), "tests/a.robot")
        IndexingTestUtil.waitUntilIndexesAreReady(project)

        manager.start()
        PlatformTestUtil.waitWithEventsDispatching(
            "the interpreter of a was not checked",
            { environment.stateOf(a) != EnvironmentState.Unknown }, 10
        )

        assertFalse("start a" in calls)
    }

    fun testAFailedStartBlocksOnlyItsModule() {
        val a = module("a", sdk("python-a"), "tests/a.robot")
        val b = module("b", sdk("python-b"), "tests/b.robot")

        manager.reportStartFailure(b)

        assertTrue(manager.isStartBlocked(b))
        assertFalse(manager.isStartBlocked(a))
        assertFalse(manager.isStartBlocked)
    }

    fun testRestartStopsAllAndStartsEveryModule() {
        val a = module("a", sdk("python-a"), "tests/a.robot")
        val b = module("b", sdk("python-b"), "tests/b.robot")
        environment.checks.setState(environment.interpreterOf(a), usable)
        environment.checks.setState(environment.interpreterOf(b), usable)
        IndexingTestUtil.waitUntilIndexesAreReady(project)
        manager.reportStartFailure(b)

        manager.restart()
        waitForCalls(3)

        assertEquals("stop all", calls.first())
        assertContainsElements(calls.drop(1), "start a", "start b")
        assertFalse(manager.isStartBlocked(b))
    }

    fun testAnUnusableResultStopsOnlyTheModulesWithThatInterpreter() {
        val a = module("a", sdk("python-a"), "tests/a.robot")
        val b = module("b", sdk("python-b"), "tests/b.robot")
        running.addAll(listOf("a", "b"))

        manager.environmentChanged(environment.interpreterOf(b), notInstalled)

        assertEquals(listOf("stop b"), calls.toList())
        assertEquals(ServerStatus.started, manager.statusOf(a))
        assertEquals(ServerStatus.none, manager.statusOf(b))
    }

    fun testRestartingOneModuleLeavesTheOthers() {
        module("a", sdk("python-a"), "tests/a.robot")
        val b = module("b", sdk("python-b"), "tests/b.robot")
        environment.checks.setState(environment.interpreterOf(b), usable)
        running.addAll(listOf("a", "b"))

        manager.restartModule(b)

        assertEquals(listOf("stop b", "start b"), calls.toList())
    }

    fun testASettingTheServersReadRestartsEachOnce() {
        val a = module("a", sdk("python-a"), "tests/a.robot")
        val b = module("b", sdk("python-b"), "tests/b.robot")
        environment.checks.setState(environment.interpreterOf(a), usable)
        environment.checks.setState(environment.interpreterOf(b), usable)
        running.addAll(listOf("a", "b"))
        project.recordServerSnapshot(a)
        project.recordServerSnapshot(b)

        RobotCodeProjectConfiguration.getInstance(project).completionHeaderStyle = "*** {name} ***"
        project.publishRobotCodeSettingsChanged()
        waitForCalls(4)

        assertSameElements(calls.toList(), "stop a", "start a", "stop b", "start b")
    }

    fun testANewInterpreterOfOneModuleRestartsOnlyIt() {
        module("a", sdk("python-a"), "tests/a.robot")
        val b = module("b", sdk("python-b"), "tests/b.robot")
        running.addAll(listOf("a", "b"))
        // the interpreters of the modules as the startup activity found them
        environment.resetForTests()

        // the startup activity's watcher of the workspace model may see the change first
        ModuleRootModificationUtil.setModuleSdk(b, sdk("python-b2"))
        environment.workspaceChanged(emptyList())
        waitForCalls(1)

        assertEquals("stop b", calls.first())
        assertFalse("stop a" in calls)
    }

    fun testAnAddedModuleWithRobotFilesStarts() {
        val c = module("c", sdk("python-c"), "tests/c.robot")
        val web = module("web", sdk("python-web"), "main.py")
        environment.checks.setState(environment.interpreterOf(c), usable)
        environment.checks.setState(environment.interpreterOf(web), usable)
        IndexingTestUtil.waitUntilIndexesAreReady(project)

        manager.modulesAdded(listOf(c, web))
        waitForCalls(1)

        assertEquals(listOf("start c"), calls.toList())
    }

    fun testARemovedModuleStopsItsServer() {
        val a = module("a", sdk("python-a"), "tests/a.robot")
        val c = module("c", sdk("python-c"), "tests/c.robot")
        environment.checks.setState(environment.interpreterOf(a), usable)
        environment.checks.setState(environment.interpreterOf(c), usable)
        IndexingTestUtil.waitUntilIndexesAreReady(project)
        manager.start()
        waitForCalls(2)
        environment.resetForTests()

        WriteAction.run<Throwable> { ModuleManager.getInstance(project).disposeModule(c) }
        // the startup activity's watcher of the workspace model may see the change first
        environment.workspaceChanged(emptyList())
        waitForCalls(3)

        assertEquals("stop c", calls.last())
        assertFalse("stop a" in calls)
    }

    // the result of the new interpreter is older than the change, for example from before an installation
    fun testANewInterpreterOfAModuleIsCheckedAgain() {
        val a = module("a", sdk("python-a"), "tests/a.robot")
        val shared = sdk("python-shared")
        module("b", shared, "tests/b.robot")
        running.add("a")
        environment.resetForTests()
        environment.checks.setState(pythonInterpreterOf(shared), notInstalled)

        ModuleRootModificationUtil.setModuleSdk(a, shared)
        environment.workspaceChanged(emptyList())

        PlatformTestUtil.waitWithEventsDispatching(
            "the interpreter was not checked again",
            { environment.state(pythonInterpreterOf(shared)) != notInstalled }, 10
        )
    }

    fun testAChangedSelectionOfOneModuleRestartsOnlyItsServer() {
        val a = module("a", sdk("python-a"), "tests/a.robot")
        val b = module("b", sdk("python-b"), "tests/b.robot")
        environment.checks.setState(environment.interpreterOf(a), usable)
        environment.checks.setState(environment.interpreterOf(b), usable)
        running.addAll(listOf("a", "b"))
        project.recordServerSnapshot(a)
        project.recordServerSnapshot(b)
        val decisions = project.restartDecisions

        RobotCodePersonalConfiguration.getInstance(project).setProfiles("b", listOf("ci"))
        project.publishRobotCodeSettingsChanged()
        PlatformTestUtil.waitWithEventsDispatching(
            "no decision after the settings change", { project.restartDecisions > decisions }, 10
        )
        waitForCalls(2)

        assertEquals(listOf("stop b", "start b"), calls.toList())
    }

    // a server that reports Robot Framework [robotVersion] and answers nothing else
    private fun serverWithRobot(robotVersion: String): RobotCodeServerApi {
        return Proxy.newProxyInstance(javaClass.classLoader, arrayOf(RobotCodeServerApi::class.java)) { _, method, _ ->
            if (method.name == "projectInfo") CompletableFuture.completedFuture(ProjectInfo(robotVersion)) else null
        } as RobotCodeServerApi
    }

    private fun suite(module: Module): VirtualFile {
        val root = ModuleRootManager.getInstance(module).contentRoots.single()
        return root.findFileByRelativePath("tests/${module.name}.robot")!!
    }

    fun testTheStatusBarShowsTheServerOfTheSelectedFilesModule() {
        val a = module("a", sdk("python-a"), "tests/a.robot")
        val b = module("b", sdk("python-b"), "tests/b.robot")
        environment.checks.setState(environment.interpreterOf(a), usable)
        environment.checks.setState(environment.interpreterOf(b), usable)
        running.addAll(listOf("a", "b"))
        val info = project.robotCodeProjectInfo
        info.serverStarted(a, serverWithRobot("7.5"))
        info.serverStarted(b, serverWithRobot("7.4.2"))
        PlatformTestUtil.waitWithEventsDispatching(
            "the versions did not arrive", { info.infoOf(a) != null && info.infoOf(b) != null }, 10
        )

        assertEquals(b, manager.shownModule(suite(b)))
        assertEquals("RF 7.4.2", project.robotCodeWidgetContent(b).text)
        assertEquals(a, manager.shownModule(suite(a)))
        assertEquals("RF 7.5", project.robotCodeWidgetContent(a).text)
    }

    fun testAStoppedServerForgetsItsVersions() {
        val a = module("a", sdk("python-a"), "tests/a.robot")
        val info = project.robotCodeProjectInfo
        info.serverStarted(a, serverWithRobot("7.5"))
        PlatformTestUtil.waitWithEventsDispatching("the versions did not arrive", { info.infoOf(a) != null }, 10)

        info.serverStopped(a)

        assertNull(info.infoOf(a))
    }
}
