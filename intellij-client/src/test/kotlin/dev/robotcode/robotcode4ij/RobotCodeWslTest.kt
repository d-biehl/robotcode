package dev.robotcode.robotcode4ij

import com.intellij.execution.CantRunException
import com.intellij.execution.target.TargetBasedSdkAdditionalData
import com.intellij.execution.wsl.WSLDistribution
import com.intellij.execution.wsl.target.WslTargetEnvironmentConfiguration
import com.intellij.openapi.application.WriteAction
import com.intellij.openapi.projectRoots.ProjectJdkTable
import com.intellij.openapi.projectRoots.Sdk
import com.intellij.openapi.projectRoots.SdkAdditionalData
import com.intellij.openapi.roots.ModuleRootManager
import com.intellij.openapi.roots.ModuleRootModificationUtil
import com.intellij.openapi.util.SystemInfo
import com.intellij.remote.RemoteSdkPropertiesPaths
import com.intellij.testFramework.PlatformTestUtil
import com.intellij.testFramework.fixtures.BasePlatformTestCase
import com.jetbrains.python.sdk.PyRemoteSdkAdditionalDataMarker
import com.jetbrains.python.sdk.PythonSdkAdditionalData
import com.jetbrains.python.sdk.PythonSdkType
import dev.robotcode.robotcode4ij.lsp.RobotCodeModuleWorkspaceFolderStrategy
import dev.robotcode.robotcode4ij.lsp.langServerManager
import dev.robotcode.robotcode4ij.lsp.processIdForInstance
import org.eclipse.lsp4j.WorkspaceFolder
import java.lang.reflect.Proxy

class RobotCodeWslTest : BasePlatformTestCase() {

    // A registered SDK keeps only additional data that its type can store, so the SDKs are stand-ins.
    private fun sdk(name: String, homePath: String, data: SdkAdditionalData?): Sdk {
        return Proxy.newProxyInstance(javaClass.classLoader, arrayOf(Sdk::class.java)) { _, method, _ ->
            when (method.name) {
                "getName" -> name
                "getHomePath" -> homePath
                "getSdkAdditionalData" -> data
                else -> null
            }
        } as Sdk
    }

    private fun targetData(target: WslTargetEnvironmentConfiguration?, vararg more: Class<*>): SdkAdditionalData {
        val interfaces = arrayOf(SdkAdditionalData::class.java, TargetBasedSdkAdditionalData::class.java, *more)
        return Proxy.newProxyInstance(javaClass.classLoader, interfaces) { _, method, _ ->
            when (method.name) {
                "getTargetEnvironmentConfiguration" -> target
                "getInterpreterPath" -> "/usr/bin/python3"
                else -> null
            }
        } as SdkAdditionalData
    }

    fun testInterpreterAddedOnWsl() {
        val target = WslTargetEnvironmentConfiguration(WSLDistribution("Ubuntu"))
        val sdk = sdk("WSL Python", "/usr/bin/python3", targetData(target, RemoteSdkPropertiesPaths::class.java))

        val wsl = wslInterpreterOf(sdk)

        assertEquals("Ubuntu", wsl?.distribution?.msId)
        assertEquals("/usr/bin/python3", wsl?.interpreterPath)
        assertEquals(InterpreterKind.WSL, pythonInterpreterOf(sdk).kind)
    }

    // the platform parses the home path, which it does only on Windows
    fun testWslPythonAddedAsALocalInterpreter() {
        if (!SystemInfo.isWindows) {
            return
        }
        for (home in listOf("//wsl.localhost/Ubuntu/usr/bin/python3", "\\\\wsl$\\Ubuntu\\usr\\bin\\python3")) {
            val sdk = sdk("WSL Python", home, PythonSdkAdditionalData())

            val wsl = wslInterpreterOf(sdk)

            assertEquals(home, "Ubuntu", wsl?.distribution?.msId)
            assertEquals(home, "/usr/bin/python3", wsl?.interpreterPath)
            assertEquals(home, InterpreterKind.WSL, pythonInterpreterOf(sdk).kind)
        }
    }

    fun testLocalInterpreter() {
        val sdk = sdk("Local Python", "/usr/bin/python3", PythonSdkAdditionalData())

        assertNull(wslInterpreterOf(sdk))
        assertEquals(InterpreterKind.LOCAL, pythonInterpreterOf(sdk).kind)
    }

    fun testRemoteInterpreterOfAnotherTarget() {
        val data = targetData(null, PyRemoteSdkAdditionalDataMarker::class.java)
        val sdk = sdk("Docker Python", "/usr/bin/python3", data)

        assertNull(wslInterpreterOf(sdk))
        assertEquals(InterpreterKind.REMOTE, pythonInterpreterOf(sdk).kind)
    }

    private var originalSdk: Sdk? = null
    private var originalSdkInherited = false

    override fun setUp() {
        super.setUp()
        val rootManager = ModuleRootManager.getInstance(module)
        originalSdk = rootManager.sdk
        originalSdkInherited = rootManager.isSdkInherited
        // the interpreter changes of these tests start no checks, restarts or discoveries, which later tests would see
        project.robotCodeEnvironment.resetForTests(interpreterKnown = false)
    }

    override fun tearDown() {
        try {
            project.robotCodeEnvironment.resetForTests(interpreterKnown = false)
            if (originalSdkInherited) {
                ModuleRootModificationUtil.setSdkInherited(module)
            } else {
                ModuleRootModificationUtil.setModuleSdk(module, originalSdk)
            }
            project.robotCodeEnvironment.resetForTests()
            // a restart that the interpreter change requested would otherwise run during the next test
            PlatformTestUtil.waitWithEventsDispatching(
                "the requested restart did not finish", { !project.langServerManager.restartPending }, 10
            )
        } finally {
            super.tearDown()
        }
    }

    // a WSL Python added as a local interpreter, which a registered SDK can stand for, and which only Windows recognizes
    private fun useWslSdk(): PythonInterpreter {
        val sdk = ProjectJdkTable.getInstance().createSdk("WSL Python", PythonSdkType.getInstance())
        val modificator = sdk.sdkModificator
        modificator.homePath = "//wsl.localhost/Ubuntu/usr/bin/python3"
        WriteAction.run<Throwable> {
            modificator.commitChanges()
            ProjectJdkTable.getInstance().addJdk(sdk, testRootDisposable)
        }
        ModuleRootModificationUtil.setModuleSdk(module, sdk)
        return project.robotCodeEnvironment.interpreterOf(module)
    }

    private val usable = EnvironmentState.Checked(EnvironmentResult.Usable)

    // Without a copy of the bundled files, the WSL branch refuses to build the command line with the text about them;
    // the local branch would give a command line.
    fun testBuilderStartsAModuleWithAWslInterpreterInsideItsDistribution() {
        if (!SystemInfo.isWindows) {
            return
        }
        val interpreter = useWslSdk()
        assertEquals(InterpreterKind.WSL, interpreter.kind)
        val environment = project.robotCodeEnvironment
        environment.checks.setState(interpreter, usable)

        val result = runCatching { project.buildRobotCodeCommandLine(arrayOf("discover", "all"), module = module) }

        val expected = EnvironmentResult.WslBundledFilesNotCopied("Ubuntu").messageFor(environment.ownerOf(module))
        assertTrue(result.toString(), result.exceptionOrNull() is CantRunException)
        assertEquals(expected, result.exceptionOrNull()?.message)
    }

    // The module's folder of the light test lies outside a WSL distribution and on no drive, so it cannot be reached.
    fun testAModuleWhoseFolderTheDistributionCannotReachGetsAResultOfItsOwn() {
        if (!SystemInfo.isWindows) {
            return
        }
        val environment = project.robotCodeEnvironment
        val interpreter = useWslSdk()
        environment.checks.setState(interpreter, usable)
        environment.setWslSetup(interpreter, WslSetup("/mnt/", "/home/u/.cache/robotcode/intellij/2.8.0/bundled"))

        assertEquals(
            EnvironmentState.Checked(EnvironmentResult.WslFolderNotReachable("Ubuntu")), environment.stateOf(module)
        )
        assertEquals(usable, environment.state(interpreter))
    }

    fun testTheInitializeRequestOfAWslModulesServerCarriesNoProcessId() {
        if (!SystemInfo.isWindows) {
            return
        }
        val root = RobotCodeModuleWorkspaceFolderStrategy.instanceRootOf(module)
        assertNotNull(root)
        val folders = listOf(root!!)

        assertEquals(4711, project.processIdForInstance(folders, 4711))

        useWslSdk()

        assertNull(project.processIdForInstance(folders, 4711))
        assertEquals(4711, project.processIdForInstance(listOf(WorkspaceFolder("file:///elsewhere", "x")), 4711))
    }
}
