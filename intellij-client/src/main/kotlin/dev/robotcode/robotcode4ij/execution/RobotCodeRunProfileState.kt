package dev.robotcode.robotcode4ij.execution

import com.intellij.execution.DefaultExecutionResult
import com.intellij.execution.ExecutionException
import com.intellij.execution.ExecutionResult
import com.intellij.execution.Executor
import com.intellij.execution.executors.DefaultDebugExecutor
import com.intellij.execution.process.ProcessEvent
import com.intellij.execution.process.ProcessHandler
import com.intellij.execution.process.ProcessListener
import com.intellij.execution.process.ProcessOutputTypes
import com.intellij.execution.runners.ExecutionEnvironment
import com.intellij.execution.target.TargetEnvironment
import com.intellij.execution.target.TargetedCommandLine
import com.intellij.execution.testframework.sm.SMTestRunnerConnectionUtil
import com.intellij.execution.testframework.sm.runner.SMTRunnerConsoleProperties
import com.intellij.execution.testframework.ui.BaseTestsOutputConsoleView
import com.intellij.execution.util.ProgramParametersConfigurator
import com.intellij.execution.ui.ConsoleView
import com.intellij.openapi.actionSystem.AnAction
import com.intellij.openapi.diagnostic.logger
import com.intellij.openapi.project.Project
import com.intellij.openapi.util.Key
import com.intellij.util.execution.ParametersListUtil
import com.jetbrains.python.console.PyDebugConsoleBuilder
import com.jetbrains.python.run.PythonCommandLineState
import com.jetbrains.python.run.PythonExecution
import com.jetbrains.python.run.PythonScriptExecution
import com.jetbrains.python.run.target.HelpersAwareTargetEnvironmentRequest
import dev.robotcode.robotcode4ij.InterpreterKind
import dev.robotcode.robotcode4ij.PythonInterpreter
import dev.robotcode.robotcode4ij.RobotCodeBundle
import dev.robotcode.robotcode4ij.RobotCodeHelpers
import dev.robotcode.robotcode4ij.configuration.RobotCodeProjectConfiguration
import dev.robotcode.robotcode4ij.debugging.IRobotCodeDebugProtocolServer
import dev.robotcode.robotcode4ij.debugging.RobotCodeDebugProtocolClient
import dev.robotcode.robotcode4ij.debugging.RobotExitedEventArguments
import dev.robotcode.robotcode4ij.debugging.awaitRequest
import dev.robotcode.robotcode4ij.defaultPathArguments
import dev.robotcode.robotcode4ij.pythonInterpreterOf
import dev.robotcode.robotcode4ij.robotCodeArguments
import dev.robotcode.robotcode4ij.robotSettings
import dev.robotcode.robotcode4ij.ideRootPythonPath
import dev.robotcode.robotcode4ij.testing.testManger
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.future.await
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import org.eclipse.lsp4j.debug.ConfigurationDoneArguments
import org.eclipse.lsp4j.debug.InitializeRequestArguments
import org.eclipse.lsp4j.debug.TerminateArguments
import org.eclipse.lsp4j.debug.services.IDebugProtocolServer
import org.eclipse.lsp4j.jsonrpc.debug.DebugLauncher
import java.io.IOException
import java.net.ServerSocket
import java.net.Socket
import java.util.concurrent.CompletableFuture
import java.util.function.Function
import kotlin.io.path.pathString
import kotlin.uuid.ExperimentalUuidApi
import kotlin.uuid.Uuid

/** Whether a run with the executor [executorId] starts the RobotCode debugger in debug mode, whatever its runner. */
internal fun isDebugExecutor(executorId: String): Boolean = executorId == DefaultDebugExecutor.EXECUTOR_ID

/**
 * The arguments after `debug`: the options of `robotcode debug`, with the port of the debugger connection and the
 * debugger [options] in the order of VS Code's launcher, each only when it differs from the debugger's default, then a
 * `--` separator and the arguments for Robot Framework, only when there are any. Stop on entry applies only to Debug.
 */
internal fun debugArguments(
    debug: Boolean, port: Int, options: RunDebugOptions, robotArguments: List<String>
): List<String> {
    return buildList {
        if (!debug) {
            add("--no-debug")
        }
        addAll(listOf("--tcp", port.toString()))
        if (options.connectionTimeoutSeconds != DEBUGGER_CONNECT_TIMEOUT_SECONDS) {
            addAll(listOf("--wait-for-client-timeout", options.connectionTimeoutSeconds.toString()))
        }
        if (options.outputMessages) {
            add("--output-messages")
        }
        if (!options.outputLog) {
            add("--no-output-log")
        }
        if (options.outputTimestamps) {
            add("--output-timestamps")
        }
        if (options.stopOnEntry && debug) {
            add("--stop-on-entry")
        }
        addAll(ParametersListUtil.parse(options.debuggerArguments))
        if (robotArguments.isNotEmpty()) {
            add("--")
            addAll(robotArguments)
        }
    }
}

private val SHELL_SAFE_WORD = Regex("[\\w@%+=:,./-]+")

/** [words] as one command line in POSIX quoting, as Python's `shlex.join` writes it, for `shlex.split` to restore. */
internal fun posixCommandLine(words: List<String>): String {
    return words.joinToString(" ") { word ->
        when {
            word.isEmpty() -> "''"
            SHELL_SAFE_WORD.matches(word) -> word
            else -> "'" + word.replace("'", "'\"'\"'") + "'"
        }
    }
}

/**
 * The wrapper option of a run: `--wrapper` with the typed command, which `robotcode` splits with `shlex`, so that it
 * gets the same words on every operating system, or `--no-wrapper`; nothing when the wrapper of the profile applies.
 */
internal fun wrapperArguments(options: RunDebugOptions): List<String> {
    return when (options.wrapper) {
        RobotRunWrapper.CUSTOM ->
            listOf("--wrapper", posixCommandLine(ParametersListUtil.parse(options.wrapperCommand)))
        RobotRunWrapper.NONE -> listOf("--no-wrapper")
        RobotRunWrapper.INHERIT, RobotRunWrapper.PROFILE -> listOf()
    }
}

/**
 * The arguments of a run after the bundled `robotcode`: the global options as for the other `robotcode` commands, with
 * the selected [profiles] but without the robotcode extra args, as in VS Code, then the default [paths] of the "Robot"
 * settings page, which discovery passes too, the wrapper and the `robotcode` arguments of the [options], `debug` and
 * [debugArguments].
 */
internal fun runArguments(
    profiles: List<String>, paths: List<String>, debug: Boolean, port: Int, options: RunDebugOptions,
    robotArguments: List<String>
): List<String> {
    return robotCodeArguments(
        extraArgs = listOf(), format = "", noColor = false, noPager = true, profiles = profiles,
        args = defaultPathArguments(paths) + wrapperArguments(options) +
            ParametersListUtil.parse(options.robotCodeArguments) + listOf("debug") +
            debugArguments(debug, port, options, robotArguments)
    )
}

/**
 * The profiles that a run selects with `-p`: the [projectSelection] for [RobotRunProfilesKind.PROJECT], none for
 * [RobotRunProfilesKind.DEFAULTS], so that the `default-profiles` of `robot.toml` apply, and the configuration's
 * [names] for [RobotRunProfilesKind.CUSTOM].
 */
internal fun resolveRunProfiles(
    kind: RobotRunProfilesKind, names: List<String>, projectSelection: List<String>
): List<String> {
    return when (kind) {
        RobotRunProfilesKind.PROJECT -> projectSelection
        RobotRunProfilesKind.DEFAULTS -> listOf()
        RobotRunProfilesKind.CUSTOM -> names.map { it.trim() }.filter { it.isNotEmpty() }
    }
}

/** The environment variables of the "Robot" settings page, without pairs that have no name. */
internal fun robotEnvironment(settings: RobotCodeProjectConfiguration.ProjectState): Map<String, String> {
    return settings.robotEnv.mapKeys { it.key.trim() }.filterKeys { it.isNotEmpty() }
}

/** A port that the operating system has free now, for the debugger connection of a run. */
internal fun freeDebugPort(): Int = ServerSocket(0).use { it.localPort }

/** The reason why a run cannot use [interpreter], or null when it can. */
internal fun interpreterRefusal(interpreter: PythonInterpreter): String? {
    val remote = interpreter.kind == InterpreterKind.REMOTE || interpreter.kind == InterpreterKind.WSL
    return if (remote) RobotCodeBundle.message("run.remoteInterpreter") else null
}

@OptIn(ExperimentalUuidApi::class)
private fun initializeArguments() = InitializeRequestArguments().apply {
    clientID = Uuid.random().toString()
    adapterID = Uuid.random().toString()
    
    clientName = "RobotCode4IJ"
    locale = "en_US"
    
    supportsRunInTerminalRequest = false
    supportsStartDebuggingRequest = false
    pathFormat = "path"
    supportsVariableType = true
    supportsVariablePaging = true
    
    linesStartAt1 = true
    columnsStartAt1 = true
}

/**
 * The DAP handshake with the RobotCode debugger, with one configuration phase before the run starts: [configure] sends
 * the breakpoints once the debugger has sent `initialized`, and the debugger is attached before `configurationDone`
 * starts Robot Framework, because only an attached debugger pauses the run at a stop.
 */
internal suspend fun handshake(
    server: IDebugProtocolServer,
    client: RobotCodeDebugProtocolClient,
    configure: (suspend () -> Unit)?,
    initializedTimeoutMillis: Long = 5000,
) {
    val capabilities = server.initialize(initializeArguments()).awaitRequest()
    // the debugger accepts configuration requests at any time after `initialize`, so a missing event only delays them
    withTimeoutOrNull(initializedTimeoutMillis) { client.initializedEvent.await() }
    configure?.invoke()
    server.attach(emptyMap<String, Any>()).awaitRequest()
    if (capabilities.supportsConfigurationDoneRequest == true) {
        server.configurationDone(ConfigurationDoneArguments()).awaitRequest()
    }
}

/** As long as the RobotCode debugger waits for its client by default (`--wait-for-client-timeout`), in seconds. */
internal const val DEBUGGER_CONNECT_TIMEOUT_SECONDS = 15

private const val CONNECT_RETRY_MILLIS = 100L

private const val MILLIS_PER_SECOND = 1000L

/**
 * Connects to the debugger of [handler]'s process at [port], trying for at most [timeoutMillis]. When that fails while
 * the process still runs, says so in the run's console and ends the process. Returns the connection, or null.
 */
internal suspend fun connectDebugger(
    handler: ProcessHandler, port: Int, timeoutMillis: Long = DEBUGGER_CONNECT_TIMEOUT_SECONDS * MILLIS_PER_SECOND,
    retryMillis: Long = CONNECT_RETRY_MILLIS
): Socket? {
    val socket = withTimeoutOrNull(timeoutMillis) {
        var connected: Socket? = null
        while (connected == null) {
            connected = try {
                withContext(Dispatchers.IO) { Socket("127.0.0.1", port) }
            } catch (_: IOException) {
                delay(retryMillis)
                null
            }
        }
        connected
    }
    if (socket == null && !handler.isProcessTerminated && !handler.isProcessTerminating) {
        handler.notifyTextAvailable(
            RobotCodeBundle.message("debugger.notConnected", timeoutMillis / MILLIS_PER_SECOND) + "\n",
            ProcessOutputTypes.SYSTEM
        )
        handler.destroyProcess()
    }
    return socket
}

/**
 * Starts a Robot Framework run through PyCharm's target-aware Python execution, so the configuration's interpreter,
 * environment, working directory and `PYTHONPATH` options apply, and connects to the RobotCode debugger of the run.
 */
class RobotCodeRunProfileState(private val config: RobotCodeRunConfiguration, environment: ExecutionEnvironment) :
    PythonCommandLineState(config, environment), ProcessListener {
    
    companion object {
        val DEBUG_PORT: Key<Int> = Key.create("ROBOTCODE_DEBUG_PORT")
        const val TESTFRAMEWORK_NAME = "RobotCode"
    }
    
    val debugClient = RobotCodeDebugProtocolClient()

    // the coroutines of the run, which end with its process
    val runScope = RobotCodeRunScope()

    // the debugger, once the connection to it stands
    @Volatile
    var debugServer: IRobotCodeDebugProtocolServer? = null
        private set

    // the configuration phase of the handshake, provided by the debug process; a run without one configures nothing
    var configuration: (suspend () -> Unit)? = null

    // the handler of the started process, whose output fence orders the process output before the debugger events
    var processHandler: RobotCodeProcessHandler? = null
        private set

    // the debugger while the connection to it is up
    @Volatile
    private var connectedServer: IRobotCodeDebugProtocolServer? = null

    private var terminateResponse: CompletableFuture<Void>? = null

    @Volatile
    private var socket: Socket? = null

    // the output files that Robot Framework reported when it ended
    @Volatile
    var robotExited: RobotExitedEventArguments? = null
        private set

    init {
        debugClient.onTerminated.advise(runScope.lifetime) {
            connectedServer = null
            socket?.close()
        }
        // the files are written when Robot Framework reports them, a moment before the process ends
        debugClient.onRobotExited.advise(runScope.lifetime) { exited ->
            robotExited = exited
            runDebugOptions?.let { openReportedOutputFile(environment.project, it.openOutputAfterRun, exited) }
        }
    }

    private var debugPort = 0

    // the "Run & Debug" values of the run, with the project defaults as they are when it starts
    private var runDebugOptions: RunDebugOptions? = null
    
    private var consoleProperties: SMTRunnerConsoleProperties? = null

    /** The test tree console of the run, which the Robot Framework session shows also when the run's console is not. */
    internal var testTreeConsole: RobotCodeRunnerConsoleView? = null
        private set

    /** Whether the run also has a session of PyCharm's Python debugger; the Debug runner sets it before the run. */
    internal var pythonSession = false
    
    override fun buildPythonExecution(helpersAwareRequest: HelpersAwareTargetEnvironmentRequest): PythonExecution {
        interpreterRefusal(pythonInterpreterOf(sdk))?.let { throw ExecutionException(it) }
        
        val project = environment.project
        val debug = isDebugExecutor(environment.executor.id)
        val testManager = project.testManger
        // the macros of the stored values, expanded with the data context of the run
        val configurator = ProgramParametersConfigurator()
        val settings = project.robotSettings
        // the module of the configuration: its discovery, its roots and its profile selection
        val module = config.module
        val robotArguments = robotFrameworkArguments(
            mergeRobotOptions(settings, config.options, project.ideRootPythonPath(settings, module)),
            testManager.testItemsOf(module), testManager.supportsParseInclude(module),
            expandPath = { configurator.expandPathAndMacros(it, config.module, project) ?: it },
            parseArguments = { ProgramParametersConfigurator.expandMacrosAndParseParameters(it) }
        )
        // a port of its own for every run, so that runs started at the same time don't share one
        debugPort = freeDebugPort()
        
        return PythonScriptExecution().apply {
            pythonScriptPath = Function { RobotCodeHelpers.robotCodePath.pathString }
            additionalInterpreterParameters.addAll(listOf("-u", "-X", "utf8"))
            charset = Charsets.UTF_8
            // the module's selection as it is now, so that a change of it reaches existing configurations
            val profiles = config.runProfiles()
            val options = resolveRunDebugOptions(settings, config.options).also { runDebugOptions = it }
            addParameters(runArguments(profiles, settings.robotPaths, debug, debugPort, options, robotArguments))
            // PyCharm adds the configuration's environment variables and .env files afterwards, so they win
            robotEnvironment(settings).forEach { (name, value) -> addEnvironmentVariable(name, value) }
        }
    }
    
    override fun createProcessHandler(
        process: Process, commandLine: String, targetEnvironment: TargetEnvironment,
        targetedCommandLine: TargetedCommandLine
    ): ProcessHandler {
        val handler = RobotCodeProcessHandler(process, commandLine, targetedCommandLine.charset, ::requestTerminate)
        processHandler = handler
        handler.putUserData(DEBUG_PORT, debugPort)
        // the run scope first, so that the end of the process cancels it before processTerminated below looks for a
        // connection to close
        handler.addProcessListener(runScope)
        handler.addProcessListener(this)
        return handler
    }
    
    // for a Debug run with "Attach Python", PyCharm's Python debug console is the run's console, because PyCharm
    // connects its prompt only to that console; it is not attached to the output, which the test tree console shows
    override fun createAndAttachConsole(
        project: Project, processHandler: ProcessHandler, executor: Executor
    ): ConsoleView {
        val properties = config.createTestConsoleProperties(executor)
        if (properties is RobotRunnerConsoleProperties) {
            properties.state = this
        }
        
        val splitterPropertyName = SMTestRunnerConnectionUtil.getSplitterPropertyName(TESTFRAMEWORK_NAME)
        val consoleView = RobotCodeRunnerConsoleView(properties, splitterPropertyName)
        SMTestRunnerConnectionUtil.initConsoleView(consoleView, TESTFRAMEWORK_NAME)
        consoleView.attachToProcess(processHandler)
        consoleProperties = properties
        testTreeConsole = consoleView
        return if (pythonSession) PyDebugConsoleBuilder(project, sdk).console else consoleView
    }
    
    override fun execute(executor: Executor): ExecutionResult? {
        val result = super.execute(executor) ?: return null
        if (result is DefaultExecutionResult) {
            addRunActions(result)
        }
        return result
    }

    /** The "Run & Debug" values that the run would use now, with the project defaults as they are at this moment. */
    internal fun currentRunDebugOptions(): RunDebugOptions =
        resolveRunDebugOptions(environment.project.robotSettings, config.options)

    /**
     * The result that the Robot Framework session of a run with a Python session shows: the test tree console with the
     * run's [processHandler] and the actions that [execute] gives a run; null before the test tree console exists.
     */
    internal fun robotSessionResult(processHandler: ProcessHandler): ExecutionResult? {
        val console = testTreeConsole ?: return null
        return DefaultExecutionResult(console, processHandler).also { addRunActions(it) }
    }

    // "Rerun Failed Tests" and the actions that open the output files
    private fun addRunActions(result: DefaultExecutionResult) {
        val console = result.executionConsole
        val properties = consoleProperties
        if (console is BaseTestsOutputConsoleView && properties != null) {
            result.setRestartActions(properties.createRerunFailedTestsAction(console))
        }
        result.setActions(*result.actions, *openOutputActions())
    }

    /** "Open Report" and "Open Log" for the tab of the run. */
    fun openOutputActions(): Array<AnAction> {
        return arrayOf(
            RobotCodeOpenOutputAction(RobotOpenOutput.REPORT, this),
            RobotCodeOpenOutputAction(RobotOpenOutput.LOG, this)
        )
    }
    
    // the platform calls this on the user interface thread, so the connection is made in the background; a process that
    // ends first cancels it
    override fun startNotified(event: ProcessEvent) {
        val handler = event.processHandler
        val port = handler.getUserData(DEBUG_PORT) ?: return
        val timeoutSeconds = runDebugOptions?.connectionTimeoutSeconds ?: DEBUGGER_CONNECT_TIMEOUT_SECONDS
        runScope.scope.launch {
            val connection = connectDebugger(handler, port, timeoutSeconds * MILLIS_PER_SECOND) ?: return@launch
            val launcher = DebugLauncher.createLauncher(
                debugClient,
                IRobotCodeDebugProtocolServer::class.java,
                connection.getInputStream(),
                connection.getOutputStream()
            )
            val server = launcher.remoteProxy
            // a process that ended while the connection was made found no connection to close in `processTerminated`
            synchronized(this@RobotCodeRunProfileState) {
                if (!isActive) {
                    connection.close()
                    return@launch
                }
                socket = connection
                connectedServer = server
            }
            debugServer = server
            debugClient.server = server
            launcher.startListening()
            try {
                handshake(server, debugClient, configuration)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                logger<RobotCodeRunProfileState>().warn("The handshake with the RobotCode debugger failed", e)
            }
        }
    }
    
    /**
     * Asks the debugger to end the run, at most once per run, because the debugger answers a second request with
     * SIGTERM; returns its response, or null without a connection to the debugger.
     */
    @Synchronized
    fun requestTerminate(): CompletableFuture<*>? {
        terminateResponse?.let { return it }
        val server = connectedServer ?: return null
        return server.terminate(TerminateArguments().apply { restart = false }).also { terminateResponse = it }
    }

    @Synchronized
    override fun processTerminated(event: ProcessEvent) {
        connectedServer = null
        socket?.close()
    }
}
