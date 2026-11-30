package dev.robotcode.robotcode4ij.execution

import com.intellij.execution.CantRunException
import com.intellij.execution.configurations.RuntimeConfigurationException
import com.intellij.execution.configurations.runConfigurationType
import com.intellij.execution.executors.DefaultRunExecutor
import com.intellij.execution.runners.ExecutionEnvironmentBuilder
import com.intellij.execution.target.HostPort
import com.intellij.execution.target.ResolvedPortBinding
import com.intellij.execution.target.TargetBasedSdkAdditionalData
import com.intellij.execution.target.TargetEnvironment
import com.intellij.execution.target.TargetEnvironment.TargetPortBinding
import com.intellij.execution.target.TargetPlatform
import com.intellij.execution.target.TargetProgressIndicator
import com.intellij.execution.target.TargetedCommandLine
import com.intellij.execution.target.TargetedCommandLineBuilder
import com.intellij.execution.target.local.LocalTargetEnvironmentRequest
import com.intellij.execution.wsl.WSLDistribution
import com.intellij.execution.wsl.target.WslTargetEnvironmentConfiguration
import com.intellij.openapi.application.ApplicationManager
import com.intellij.openapi.application.WriteAction
import com.intellij.openapi.progress.ProgressIndicator
import com.intellij.openapi.progress.runBlockingCancellable
import com.intellij.openapi.projectRoots.ProjectJdkTable
import com.intellij.openapi.projectRoots.Sdk
import com.intellij.openapi.projectRoots.SdkAdditionalData
import com.intellij.openapi.util.SystemInfo
import com.intellij.remote.RemoteSdkPropertiesPaths
import com.intellij.testFramework.fixtures.BasePlatformTestCase
import com.jetbrains.python.sdk.PyRemoteSdkAdditionalDataMarker
import com.jetbrains.python.sdk.PythonSdkType
import dev.robotcode.robotcode4ij.EnvironmentResult
import dev.robotcode.robotcode4ij.EnvironmentState
import dev.robotcode.robotcode4ij.InterpreterKind
import dev.robotcode.robotcode4ij.InterpreterOwner
import dev.robotcode.robotcode4ij.RobotCodeBundle
import dev.robotcode.robotcode4ij.RobotCodeHelpers
import dev.robotcode.robotcode4ij.WslSetup
import dev.robotcode.robotcode4ij.pythonInterpreterOf
import dev.robotcode.robotcode4ij.robotCodeEnvironment
import org.junit.Assert
import java.io.InputStream
import java.io.OutputStream
import java.lang.reflect.Proxy
import java.util.concurrent.TimeUnit
import kotlin.io.path.pathString

/** Runs with a WSL interpreter: what they report before they start, and what they start with. */
class RobotCodeWslRunTest : BasePlatformTestCase() {

    private val environment get() = project.robotCodeEnvironment
    private val factory get() = runConfigurationType<RobotCodeConfigurationType>().configurationFactories.first()
    private val usable = EnvironmentState.Checked(EnvironmentResult.Usable)
    private val bundled = "/home/u/.cache/robotcode/intellij/1.0/bundled"

    // a folder inside the distribution, which the run's mapper reaches on every operating system
    private val folderInside = "\\\\wsl$\\Ubuntu\\home\\u\\p"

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

    // A registered SDK keeps only additional data that its type can store, so the SDKs are stand-ins.
    private fun sdk(name: String, homePath: String, data: SdkAdditionalData): Sdk {
        return Proxy.newProxyInstance(javaClass.classLoader, arrayOf(Sdk::class.java)) { proxy, method, args ->
            when (method.name) {
                "getName", "toString" -> name
                "getHomePath" -> homePath
                "getSdkAdditionalData" -> data
                "getSdkType" -> PythonSdkType.getInstance()
                "hashCode" -> System.identityHashCode(proxy)
                "equals" -> proxy === args?.get(0)
                else -> null
            }
        } as Sdk
    }

    // an interpreter added "On WSL" in the distribution "Ubuntu"
    private fun onWslSdk(): Sdk {
        val target = WslTargetEnvironmentConfiguration(WSLDistribution("Ubuntu"))
        val interfaces = arrayOf(
            SdkAdditionalData::class.java, TargetBasedSdkAdditionalData::class.java,
            RemoteSdkPropertiesPaths::class.java
        )
        val data = Proxy.newProxyInstance(javaClass.classLoader, interfaces) { _, method, _ ->
            when (method.name) {
                "getTargetEnvironmentConfiguration" -> target
                "getInterpreterPath" -> "/usr/bin/python3"
                else -> null
            }
        } as SdkAdditionalData
        return sdk("WSL Python", "/usr/bin/python3", data)
    }

    // a WSL Python added as a local interpreter, which the platform recognizes only on Windows
    private fun localWslSdk(): Sdk {
        val sdk = ProjectJdkTable.getInstance().createSdk("WSL Python", PythonSdkType.getInstance())
        val modificator = sdk.sdkModificator
        modificator.homePath = "//wsl.localhost/Ubuntu/usr/bin/python3"
        WriteAction.run<Throwable> {
            modificator.commitChanges()
            ProjectJdkTable.getInstance().addJdk(sdk, testRootDisposable)
        }
        return sdk
    }

    private fun dockerSdk() =
        sdk("Docker Python", "/usr/bin/python3", object : SdkAdditionalData, PyRemoteSdkAdditionalDataMarker {})

    // a configuration with [sdk] in [workingDirectory], whose interpreter has [state]
    private fun configurationWith(
        sdk: Sdk, state: EnvironmentState? = usable, workingDirectory: String = folderInside
    ): RobotCodeRunConfiguration {
        val configuration = RobotCodeRunConfiguration(project, factory).apply {
            isUseModuleSdk = false
            this.sdk = sdk
            this.workingDirectory = workingDirectory
        }
        val interpreter = pythonInterpreterOf(sdk)
        if (state != null) {
            environment.checks.setState(interpreter, state)
        }
        if (interpreter.kind == InterpreterKind.WSL) {
            environment.setWslSetup(interpreter, WslSetup("/mnt/", bundled))
        }
        return configuration
    }

    private fun stateOf(configuration: RobotCodeRunConfiguration) = configuration.getState(
        DefaultRunExecutor.getRunExecutorInstance(),
        ExecutionEnvironmentBuilder.create(project, DefaultRunExecutor.getRunExecutorInstance(), configuration).build()
    ) as RobotCodeRunProfileState

    private fun problem(configuration: RobotCodeRunConfiguration): RuntimeConfigurationException? {
        return try {
            configuration.checkConfiguration()
            null
        } catch (e: RuntimeConfigurationException) {
            e
        }
    }

    private fun wslSdks(): List<Sdk> = listOfNotNull(onWslSdk(), localWslSdk().takeIf { SystemInfo.isWindows })

    fun testAUsableWslInterpreterOfEitherFormRunsInsideItsDistribution() {
        for (sdk in wslSdks()) {
            val wslRun = stateOf(configurationWith(sdk)).wslRun

            assertEquals(sdk.homePath, "Ubuntu", wslRun?.interpreter?.distribution?.msId)
            assertEquals(sdk.homePath, "/home/u/p", wslRun?.mapper?.toWsl(folderInside))
        }
    }

    fun testTheScriptOfAWslRunIsTheCopyInTheDistributionForEitherForm() {
        val prefixed = RunWords.plain { "/target$it" }
        for (sdk in wslSdks()) {
            val wslRun = stateOf(configurationWith(sdk)).wslRun

            assertEquals(sdk.homePath, "$bundled/tool/robotcode", runScript(wslRun, prefixed))
        }
        assertEquals("/target${RobotCodeHelpers.robotCodePath.pathString}", runScript(null, prefixed))
    }

    fun testADockerInterpreterIsStillRefused() {
        val error = Assert.assertThrows(CantRunException::class.java) { stateOf(configurationWith(dockerSdk())) }

        assertEquals(RobotCodeBundle.message("run.remoteInterpreter"), error.message)
    }

    fun testAWslInterpreterWhoseDistributionIsNotInstalledFailsWithThatResult() {
        val notInstalled = EnvironmentResult.WslDistributionNotInstalled("Ubuntu")
        val configuration = configurationWith(onWslSdk(), EnvironmentState.Checked(notInstalled))

        val error = Assert.assertThrows(CantRunException::class.java) { stateOf(configuration) }

        assertEquals(notInstalled.messageFor(InterpreterOwner.RunConfiguration), error.message)
    }

    fun testAWorkingDirectoryInAnotherDistributionFailsTheRun() {
        val configuration = configurationWith(onWslSdk(), workingDirectory = "\\\\wsl$\\Debian\\home\\u\\p")

        val error = Assert.assertThrows(CantRunException::class.java) { stateOf(configuration) }

        assertEquals(RobotCodeBundle.message("run.python.wsl.folder", "Ubuntu"), error.message)
    }

    fun testTheEditorReportsNothingForAUsableWslInterpreterOfEitherForm() {
        for (sdk in wslSdks()) {
            assertNull(sdk.homePath, problem(configurationWith(sdk)))
        }
    }

    fun testTheEditorStillReportsADockerInterpreter() {
        assertEquals(RobotCodeBundle.message("run.remoteInterpreter"), problem(configurationWith(dockerSdk()))?.message)
    }

    fun testOnlyARunThroughWslsLocalhostForwardingNamesItWhenItDoesNotConnect() {
        assertEquals(RobotCodeBundle.message("debugger.notConnected", 15), notConnectedMessage(15, false))
        assertEquals(
            RobotCodeBundle.message("debugger.notConnected.wslForwarding", 15), notConnectedMessage(15, true)
        )
    }

    fun testALocalTargetResolvesTheDebuggerPortToTheLoopback() {
        val port = freeDebugPort()
        val request = LocalTargetEnvironmentRequest().apply { targetPortBindings += TargetPortBinding(null, port) }

        val prepared = request.prepareEnvironment(TargetProgressIndicator.EMPTY)

        assertEquals(HostPort("127.0.0.1", port), debuggerEndpoint(prepared, port))
    }

    // a process of the IDE's WSL agent, which has no process id on the Windows side
    private class AgentProcess : Process() {
        override fun getOutputStream(): OutputStream = OutputStream.nullOutputStream()
        override fun getInputStream(): InputStream = InputStream.nullInputStream()
        override fun getErrorStream(): InputStream = InputStream.nullInputStream()
        override fun waitFor(): Int = 0
        override fun exitValue(): Int = 0
        override fun destroy() {}
    }

    fun testTheHandlerOfAProcessOnAnotherTargetIsThePluginsHandler() {
        val state = stateOf(configurationWith(onWslSdk()))
        val request = LocalTargetEnvironmentRequest()
        val forwarded = object : TargetEnvironment(request) {
            override val targetPortBindings: Map<TargetPortBinding, ResolvedPortBinding> = mapOf()
            override val targetPlatform = TargetPlatform.CURRENT

            override fun createProcess(commandLine: TargetedCommandLine, indicator: ProgressIndicator): Process =
                AgentProcess()

            override fun shutdown() {}
        }
        val commandLine = TargetedCommandLineBuilder(request).apply { setExePath("python3") }.build()

        val handler = state.createRunProcessHandler(AgentProcess(), "python3", forwarded, commandLine)

        assertInstanceOf(handler, RobotCodeProcessHandler::class.java)
        assertEquals(state.wslRun!!.mapper.rootPairs, handler.getUserData(RobotCodeRunProfileState.WSL_ROOT_PAIRS))
    }

    // PyCharm's WSL target waits with runBlockingCancellable while it starts the process, on the runners' thread
    fun testTheRunsStartHasTheProgressIndicatorThatTheWslTargetNeeds() {
        val started = ApplicationManager.getApplication().executeOnPooledThread<Int> {
            withProgressIndicator { runBlockingCancellable { 42 } }
        }

        assertEquals(42, started.get(30, TimeUnit.SECONDS))
    }
}
