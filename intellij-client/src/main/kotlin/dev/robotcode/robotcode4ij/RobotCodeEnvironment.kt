package dev.robotcode.robotcode4ij

import com.intellij.execution.CantRunException
import com.intellij.execution.ExecutionException
import com.intellij.execution.configurations.GeneralCommandLine
import com.intellij.execution.process.CapturingProcessHandler
import com.intellij.openapi.application.ApplicationManager
import com.intellij.openapi.application.runReadActionBlocking
import com.intellij.openapi.components.Service
import com.intellij.openapi.components.service
import com.intellij.openapi.diagnostic.thisLogger
import com.intellij.openapi.module.Module
import com.intellij.openapi.module.ModuleManager
import com.intellij.openapi.progress.runBlockingCancellable
import com.intellij.openapi.project.Project
import com.intellij.openapi.project.modules
import com.intellij.openapi.projectRoots.Sdk
import com.intellij.openapi.roots.ModuleRootManager
import com.intellij.platform.backend.workspace.workspaceModel
import com.intellij.platform.ide.progress.runWithModalProgressBlocking
import com.intellij.platform.workspace.jps.entities.SdkEntity
import com.intellij.platform.workspace.storage.EntityChange
import com.intellij.util.messages.Topic
import com.jetbrains.python.sdk.PythonSdkUtil
import dev.robotcode.robotcode4ij.configuration.RobotCodePersonalConfiguration
import dev.robotcode.robotcode4ij.editor.updateRobotCodeStatusBar
import dev.robotcode.robotcode4ij.lsp.langServerManager
import dev.robotcode.robotcode4ij.testing.testManger
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.jetbrains.annotations.PropertyKey
import org.jetbrains.annotations.TestOnly
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.io.path.Path
import kotlin.io.path.exists

/** Whose interpreter a check is about, which its texts name. */
sealed class InterpreterOwner {
    /** The interpreter of the only module of the project. */
    data object Project : InterpreterOwner()

    /** The interpreter of the module [name] in a project with several modules. */
    data class Module(val name: String) : InterpreterOwner()

    data object RunConfiguration : InterpreterOwner()
}

/** The text of [projectKey], [moduleKey] with the module's name as last parameter, or [runKey] for [owner]. */
private fun ownerMessage(
    owner: InterpreterOwner,
    @PropertyKey(resourceBundle = "messages.RobotCode") projectKey: String,
    @PropertyKey(resourceBundle = "messages.RobotCode") moduleKey: String,
    @PropertyKey(resourceBundle = "messages.RobotCode") runKey: String,
    vararg params: Any
): String = when (owner) {
    InterpreterOwner.Project -> RobotCodeBundle.message(projectKey, *params)
    is InterpreterOwner.Module -> RobotCodeBundle.message(moduleKey, *params, owner.name)
    InterpreterOwner.RunConfiguration -> RobotCodeBundle.message(runKey, *params)
}

/** What the check found out about an interpreter. */
sealed class EnvironmentResult {
    /** The text for the user about the interpreter of the project, or null when it is usable. */
    val message: String? get() = messageFor(InterpreterOwner.Project)

    /** The text for the user about the interpreter of [owner], or null when it is usable. */
    abstract fun messageFor(owner: InterpreterOwner): String?

    data object Usable : EnvironmentResult() {
        override fun messageFor(owner: InterpreterOwner): String? = null
    }

    data object NoInterpreter : EnvironmentResult() {
        override fun messageFor(owner: InterpreterOwner) =
            ownerMessage(owner, "python.noInterpreter", "module.python.noInterpreter", "run.python.noInterpreter")
    }

    data class PathNotFound(val path: String) : EnvironmentResult() {
        override fun messageFor(owner: InterpreterOwner) = ownerMessage(
            owner, "python.interpreterNotFound", "module.python.interpreterNotFound", "run.python.interpreterNotFound",
            path
        )
    }

    data class PythonTooOld(val version: String) : EnvironmentResult() {
        override fun messageFor(owner: InterpreterOwner) =
            ownerMessage(owner, "python.tooOld", "module.python.tooOld", "run.python.tooOld", version)
    }

    data object RobotNotInstalled : EnvironmentResult() {
        override fun messageFor(owner: InterpreterOwner) = ownerMessage(
            owner, "python.noRobotFramework", "module.python.noRobotFramework", "run.python.noRobotFramework"
        )
    }

    data class RobotTooOld(val version: String) : EnvironmentResult() {
        override fun messageFor(owner: InterpreterOwner) =
            ownerMessage(owner, "python.robotTooOld", "module.python.robotTooOld", "run.python.robotTooOld", version)
    }

    // a run refuses a remote interpreter before it is checked, with a text of its own
    data object Remote : EnvironmentResult() {
        override fun messageFor(owner: InterpreterOwner) =
            ownerMessage(owner, "python.remote", "module.python.remote", "python.remote")
    }
}

/**
 * The state of the check of one interpreter.
 */
sealed class EnvironmentState {
    data object Unknown : EnvironmentState()
    data object Checking : EnvironmentState()
    data class Checked(val result: EnvironmentResult) : EnvironmentState()

    /** The check itself failed, so nothing is known about the interpreter. */
    data class Failed(val reason: String) : EnvironmentState()

    val isUsable: Boolean
        get() = this is Checked && result == EnvironmentResult.Usable

    /** The text for the user about the interpreter of the project. */
    val message: String
        get() = messageFor(InterpreterOwner.Project)

    /**
     * The text for the user about the interpreter of [owner]. A run waits for the check of its interpreter, so only the
     * interpreter of a module is still being checked when its text is shown.
     */
    fun messageFor(owner: InterpreterOwner): String = when (this) {
        is Checked -> result.messageFor(owner) ?: ""
        is Failed -> ownerMessage(
            owner, "python.checkFailed", "module.python.checkFailed", "run.python.checkFailed", reason
        )
        else -> ownerMessage(owner, "python.checking", "module.python.checking", "python.checking")
    }
}

enum class InterpreterKind { NONE, LOCAL, REMOTE }

/**
 * An interpreter, identified by its kind, the name of its SDK and its home path.
 */
data class PythonInterpreter(val kind: InterpreterKind, val sdkName: String?, val homePath: String?)

fun pythonInterpreterOf(sdk: Sdk?): PythonInterpreter {
    return when {
        sdk == null -> PythonInterpreter(InterpreterKind.NONE, null, null)
        PythonSdkUtil.isRemote(sdk) -> PythonInterpreter(InterpreterKind.REMOTE, sdk.name, sdk.homePath)
        else -> PythonInterpreter(InterpreterKind.LOCAL, sdk.name, sdk.homePath)
    }
}

/**
 * The result that is known without running the interpreter, or null when the interpreter has to be probed.
 */
internal fun classifyInterpreter(interpreter: PythonInterpreter): EnvironmentResult? {
    return when (interpreter.kind) {
        InterpreterKind.NONE -> EnvironmentResult.NoInterpreter
        // its path is a path on another machine
        InterpreterKind.REMOTE -> EnvironmentResult.Remote
        InterpreterKind.LOCAL -> {
            val path = interpreter.homePath
            if (path == null || !Path(path).exists()) EnvironmentResult.PathNotFound(path ?: "") else null
        }
    }
}

/**
 * The states of the interpreters and their checks: at most one check per interpreter runs at a time, on [scope].
 * [onChange] gets every change of a state.
 */
internal class EnvironmentChecks(
    private val scope: CoroutineScope,
    private val check: suspend (PythonInterpreter) -> EnvironmentState,
    private val onChange: (PythonInterpreter, EnvironmentState) -> Unit
) {
    private class RunningCheck {
        val result = CompletableDeferred<EnvironmentState>()
        lateinit var job: Job

        // set when a new check was requested while this one ran
        var again = false
    }

    private val lock = Any()
    private val states = HashMap<PythonInterpreter, EnvironmentState>()
    private val running = HashMap<PythonInterpreter, RunningCheck>()

    fun state(interpreter: PythonInterpreter): EnvironmentState {
        return synchronized(lock) { states[interpreter] ?: EnvironmentState.Unknown }
    }

    /** Starts a check when the interpreter has not been checked yet. */
    fun request(interpreter: PythonInterpreter) {
        synchronized(lock) {
            if (interpreter !in states) start(interpreter) else null
        }?.let { begin(interpreter, it) }
    }

    /** Starts a new check; a check that is running is followed by a new one, whose result counts. */
    fun reset(interpreter: PythonInterpreter): Deferred<EnvironmentState> {
        var started = false
        val check = synchronized(lock) {
            running[interpreter]?.also { it.again = true } ?: start(interpreter).also { started = true }
        }
        if (started) begin(interpreter, check)
        return check.result
    }

    /** The result of the running check, or null when no check runs. */
    fun running(interpreter: PythonInterpreter): Deferred<EnvironmentState>? {
        return synchronized(lock) { running[interpreter]?.result }
    }

    /** The interpreters whose last check found them not usable or failed. */
    fun notUsable(): List<PythonInterpreter> {
        return synchronized(lock) {
            states.filter { (_, state) ->
                state is EnvironmentState.Failed || (state is EnvironmentState.Checked && !state.isUsable)
            }.keys.toList()
        }
    }

    @TestOnly
    internal fun setState(interpreter: PythonInterpreter, state: EnvironmentState?) {
        synchronized(lock) {
            if (state == null) states.remove(interpreter) else states[interpreter] = state
        }
    }

    @TestOnly
    internal fun clear() {
        synchronized(lock) {
            states.clear()
        }
    }

    private fun start(interpreter: PythonInterpreter): RunningCheck {
        val check = RunningCheck()
        running[interpreter] = check
        states[interpreter] = EnvironmentState.Checking
        // starts after Checking is published, so that the result is published after it
        check.job = scope.launch(start = CoroutineStart.LAZY) {
            try {
                while (true) {
                    val state = try {
                        check(interpreter)
                    } catch (e: CancellationException) {
                        throw e
                    } catch (e: Exception) {
                        EnvironmentState.Failed(e.message ?: e.javaClass.simpleName)
                    }
                    val done = synchronized(lock) {
                        if (check.again) {
                            check.again = false
                            false
                        } else {
                            running.remove(interpreter)
                            states[interpreter] = state
                            true
                        }
                    }
                    if (done) {
                        onChange(interpreter, state)
                        check.result.complete(state)
                        return@launch
                    }
                }
            } finally {
                // a check that ended without a result, for example with the project, leaves no state behind
                if (!check.result.isCompleted) {
                    synchronized(lock) {
                        if (running[interpreter] === check) {
                            running.remove(interpreter)
                            states.remove(interpreter)
                        }
                    }
                    check.result.cancel()
                }
            }
        }
        return check
    }

    private fun begin(interpreter: PythonInterpreter, check: RunningCheck) {
        onChange(interpreter, EnvironmentState.Checking)
        check.job.start()
    }
}

/**
 * Gets every change of the state of an interpreter's check.
 */
fun interface RobotCodeEnvironmentListener {
    fun stateChanged(interpreter: PythonInterpreter, state: EnvironmentState)
}

/**
 * Owns the state of the environment check. Consumers read the state and do not wait for it.
 */
@Service(Service.Level.PROJECT)
class RobotCodeEnvironment(private val project: Project, private val scope: CoroutineScope) {
    companion object {
        @Topic.ProjectLevel
        val TOPIC = Topic(RobotCodeEnvironmentListener::class.java, Topic.BroadcastDirection.NONE)

        const val PROBE_TIMEOUT_MILLIS = 30_000
    }

    internal val checks = EnvironmentChecks(scope, ::runCheck) { interpreter, state ->
        if (!project.isDisposed) {
            project.messageBus.syncPublisher(TOPIC).stateChanged(interpreter, state)
        }
    }

    /** Set once the project is known to use Robot Framework, when it has Robot Framework files or one was opened. */
    @Volatile
    var isRobotProject = false
        private set

    private val lock = Any()

    // what a module looked like when the workspace model changed last
    private data class ModuleSnapshot(val interpreter: PythonInterpreter, val contentRoots: List<String>)

    // the modules when the workspace model changed last, by name, null before the startup activity
    private var lastModules: Map<String, ModuleSnapshot>? = null

    private val watching = AtomicBoolean(false)

    // without [interpreterKnown], as before the startup activity watches the workspace model
    @TestOnly
    internal fun resetForTests(interpreterKnown: Boolean = true) {
        checks.clear()
        isRobotProject = false
        synchronized(lock) {
            lastModules = if (interpreterKnown) moduleSnapshots() else null
        }
    }

    /** The interpreter of [module], its own or the inherited one, which the language server of the module uses. */
    fun interpreterOf(module: Module): PythonInterpreter = pythonInterpreterOf(PythonSdkUtil.findPythonSdk(module))

    /** The state of the interpreter of [module]; modules with the same interpreter share its check. */
    fun stateOf(module: Module): EnvironmentState = checks.state(interpreterOf(module))

    fun state(interpreter: PythonInterpreter): EnvironmentState = checks.state(interpreter)

    /** Whose interpreter the texts about the interpreter of [module] name: the module's in a project with several. */
    fun ownerOf(module: Module): InterpreterOwner {
        return if (ModuleManager.getInstance(project).modules.size > 1) {
            InterpreterOwner.Module(module.name)
        } else {
            InterpreterOwner.Project
        }
    }

    fun requestCheck(interpreter: PythonInterpreter) = checks.request(interpreter)

    /** Checks the interpreter again, for example on Retry. */
    fun checkAgain(interpreter: PythonInterpreter): Deferred<EnvironmentState> {
        return checks.reset(interpreter)
    }

    /**
     * Checks every interpreter again whose last result is not usable, also the interpreters of run configurations,
     * for example on Retry and Restart.
     */
    fun checkAgainNotUsable() {
        checks.notUsable().forEach { checks.reset(it) }
    }

    /** Checks the interpreters of every module again, for example on Restart, and waits for them. */
    suspend fun checkAgainEveryInterpreter() {
        project.modules.map { interpreterOf(it) }.distinct().map { checks.reset(it) }.awaitAll()
    }

    /** Waits for the result of a running check of the interpreter, and returns at once when none runs. */
    suspend fun awaitRunningCheck(interpreter: PythonInterpreter) {
        checks.running(interpreter)?.await()
    }

    /** Waits for the running checks of the interpreters of every module. */
    suspend fun awaitRunningChecks() {
        project.modules.map { interpreterOf(it) }.distinct().forEach { awaitRunningCheck(it) }
    }

    /**
     * Throws [CantRunException] with the text of the result unless [interpreter] is usable. Without a result, or after
     * a failed check, it checks first, with a progress dialog that can be cancelled on the EDT. The texts name
     * [owner], by default the run configuration.
     */
    fun ensureUsableForRun(
        interpreter: PythonInterpreter, owner: InterpreterOwner = InterpreterOwner.RunConfiguration
    ) {
        var state = checks.state(interpreter)
        if (state !is EnvironmentState.Checked) {
            state = try {
                if (ApplicationManager.getApplication().isDispatchThread) {
                    val title = ownerMessage(
                        owner, "python.check.progress", "module.python.check.progress", "run.python.check.progress"
                    )
                    runWithModalProgressBlocking(project, title) {
                        resultForRun(interpreter)
                    }
                } else {
                    runBlockingCancellable { resultForRun(interpreter) }
                }
            } catch (_: CancellationException) {
                throw CantRunException(
                    ownerMessage(
                        owner, "python.check.cancelled", "module.python.check.cancelled", "run.python.check.cancelled"
                    )
                )
            }
        }
        if (!state.isUsable) {
            throw CantRunException(state.messageFor(owner))
        }
    }

    private suspend fun resultForRun(interpreter: PythonInterpreter): EnvironmentState {
        return when (checks.state(interpreter)) {
            is EnvironmentState.Checked -> checks.state(interpreter)
            is EnvironmentState.Failed -> checks.reset(interpreter).await()
            else -> {
                checks.request(interpreter)
                checks.running(interpreter)?.await() ?: checks.state(interpreter)
            }
        }
    }

    /**
     * Marks the project as a Robot Framework project. The discoveries and the servers of the modules start with the
     * results of their interpreters, which are checked without one.
     */
    fun markRobotProject() {
        if (isRobotProject) {
            return
        }
        isRobotProject = true
        project.updateRobotCodeStatusBar()
        // like VS Code, which activates RobotCode only in workspaces with Robot Framework files
        project.announceNewVersion()
        startAgain()
    }

    /**
     * Starts RobotCode as when the project is opened, for example when "Disable extension" is unchecked: the discoveries
     * and the servers of the modules start once their interpreters are usable.
     */
    fun startAgain() {
        if (!isRobotProject) {
            return
        }
        project.testManger.refreshDebounced()
        project.langServerManager.start()
    }

    /**
     * Follows the changes of the workspace model: a module with another interpreter restarts its server and its
     * discovery, an added module starts them, a removed module stops its server, and an SDK change of an interpreter that
     * is not usable checks it again.
     */
    fun watchWorkspaceModel() {
        if (!watching.compareAndSet(false, true)) {
            return
        }
        synchronized(lock) {
            lastModules = moduleSnapshots()
        }
        scope.launch {
            project.workspaceModel.eventLog.collect { event ->
                workspaceChanged(event.getChanges(SdkEntity::class.java))
            }
        }
    }

    internal fun workspaceChanged(sdkChanges: List<EntityChange<SdkEntity>>) {
        followModules()

        // an interpreter that is not usable, a module's or a run configuration's, is checked again when its SDK changes
        val changedSdks = sdkChanges.mapNotNullTo(HashSet()) { (it.oldEntity ?: it.newEntity)?.name }
        checks.notUsable().filter { it.sdkName in changedSdks }.forEach { checks.reset(it) }
    }

    // the interpreter and the content roots of each module, by the module's name
    private fun moduleSnapshots(): Map<String, ModuleSnapshot> {
        return runReadActionBlocking {
            project.modules.associate {
                it.name to ModuleSnapshot(interpreterOf(it), ModuleRootManager.getInstance(it).contentRootUrls.toList())
            }
        }
    }

    // A module that got another interpreter restarts its server and its discovery alone, after its interpreter is
    // checked again, also when it has an older result; the snapshots of the module's old start are dropped, so that
    // the restart manager does not restart it once more. A module that was added, or whose content roots changed, as
    // after it was added in two steps, starts them when it contains Robot Framework files now. A renamed module counts
    // as removed and added.
    private fun followModules() {
        val current = moduleSnapshots()
        val last = synchronized(lock) {
            lastModules.also { lastModules = current }
        } ?: return
        (last.keys - current.keys).forEach { name ->
            // a renamed module, the new one with the same content roots, keeps its profile selection
            val roots = last[name]?.contentRoots.orEmpty()
            val renamed = current.entries.firstOrNull { (other, now) ->
                other !in last && roots.isNotEmpty() && now.contentRoots == roots
            }
            renamed?.let { RobotCodePersonalConfiguration.getInstance(project).renameModule(name, it.key) }
            project.langServerManager.moduleRemoved(name)
            project.testManger.moduleRemoved(name)
        }
        if (!(isRobotProject || project.langServerManager.isRunning)) {
            return
        }
        val manager = ModuleManager.getInstance(project)
        val changed = current.filter { (name, now) -> name in last && last[name]?.interpreter != now.interpreter }.keys
            .mapNotNull { manager.findModuleByName(it) }
        changed.forEach { module ->
            project.forgetSnapshots(module)
            checks.reset(interpreterOf(module))
            project.langServerManager.restartModule(module)
        }
        val added = current.filter { (name, now) -> last[name]?.contentRoots != now.contentRoots }.keys
            .mapNotNull { manager.findModuleByName(it) }
        if (added.isNotEmpty()) {
            project.langServerManager.modulesAdded(added)
        }
        if (changed.isNotEmpty() || added.isNotEmpty()) {
            project.testManger.refreshDebounced(changed + added)
        }
    }

    private suspend fun runCheck(interpreter: PythonInterpreter): EnvironmentState {
        classifyInterpreter(interpreter)?.let { return EnvironmentState.Checked(it) }

        val commandLine = GeneralCommandLine(interpreter.homePath!!, "-u", "-X", "utf8", "-c", PROBE_SNIPPET)
            .withCharset(Charsets.UTF_8)
        val output = try {
            withContext(Dispatchers.IO) {
                CapturingProcessHandler(commandLine).runProcess(PROBE_TIMEOUT_MILLIS, true)
            }
        } catch (e: ExecutionException) {
            thisLogger().warn("The check of the Python interpreter could not start: ${commandLine.commandLineString}", e)
            return EnvironmentState.Failed(RobotCodeBundle.message("python.check.notStarted"))
        }

        val state = probeState(output)
        if (state is EnvironmentState.Failed) {
            thisLogger().warn(
                "The check of the Python interpreter failed: ${commandLine.commandLineString}\n" +
                    "exit code: ${output.exitCode}, timeout: ${output.isTimeout}\n" +
                    "stdout: ${output.stdout}\nstderr: ${output.stderr}"
            )
        } else {
            thisLogger().info("Checked the Python interpreter ${interpreter.homePath}: $state")
        }
        return state
    }
}

val Project.robotCodeEnvironment: RobotCodeEnvironment
    get() = this.service<RobotCodeEnvironment>()
