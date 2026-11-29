package dev.robotcode.robotcode4ij

import com.intellij.execution.CantRunException
import com.intellij.execution.ExecutionException
import com.intellij.execution.configurations.GeneralCommandLine
import com.intellij.ide.plugins.cl.PluginAwareClassLoader
import com.intellij.openapi.application.PathManager
import com.intellij.openapi.application.runReadActionBlocking
import com.intellij.openapi.components.Service
import com.intellij.openapi.components.service
import com.intellij.openapi.module.Module
import com.intellij.openapi.module.ModuleManager
import com.intellij.openapi.project.Project
import com.intellij.openapi.roots.ModuleRootManager
import com.intellij.util.messages.Topic
import com.jetbrains.python.sdk.PythonSdkUtil
import dev.robotcode.robotcode4ij.configuration.RobotCodePersonalConfiguration
import dev.robotcode.robotcode4ij.lsp.langServerManager
import dev.robotcode.robotcode4ij.testing.testManger
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.jetbrains.annotations.VisibleForTesting
import java.net.URI
import java.net.URL
import java.nio.file.Path
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicInteger
import kotlin.io.path.pathString

class RobotCodeHelpers {
    companion object {
        val basePath: Path = robotCodeBasePath(
            pluginPathOf(RobotCodeHelpers::class.java.getResource("RobotCodeHelpers.class"))
        )
        val bundledPath: Path = basePath.resolve("bundled")
        val toolPath: Path = bundledPath.resolve("tool")
        val robotCodePath: Path = toolPath.resolve("robotcode")

        /** The plugin's version as a folder name, from the descriptor that the plugin's class loader holds. */
        val versionFolder: String by lazy {
            val loader = RobotCodeHelpers::class.java.classLoader as? PluginAwareClassLoader
            val version = loader?.pluginDescriptor?.version
            (version ?: "unknown").replace(Regex("[^A-Za-z0-9._-]"), "_")
        }
    }
}

/**
 * The folder with the plugin's bundled files, below the directory from which the IDE loaded the plugin.
 */
internal fun robotCodeBasePath(pluginPath: Path?): Path {
    return (pluginPath ?: PathManager.getPluginsDir().resolve("robotcode4ij")).resolve("data")
}

/**
 * The directory of the plugin whose jar in `lib` holds [classResource], or null when the class does not come from a jar.
 * The platform's lookups of a plugin's descriptor are internal API.
 */
internal fun pluginPathOf(classResource: URL?): Path? {
    if (classResource?.protocol != "jar") {
        return null
    }
    val jar = Path.of(URI(classResource.path.substringBefore("!/")))
    return jar.parent?.parent
}

/**
 * The first module of the project, which serves the whole project when LSP4IJ runs one server for it, and which the
 * callers without a module of their own use; none in the settings for new projects.
 */
internal val Project.firstModule: Module?
    get() = if (isDefault) null else ModuleManager.getInstance(this).modules.firstOrNull()

/**
 * The arguments after the `robotcode` entry point. The extra arguments come first, so that the plugin's own options win
 * when the extra arguments set the same option; `-p` collects, so profiles among them add to [profiles].
 */
internal fun robotCodeArguments(
    extraArgs: List<String>,
    format: String,
    noColor: Boolean,
    noPager: Boolean,
    profiles: List<String>,
    args: List<String>
): List<String> {
    return buildList {
        addAll(extraArgs)
        if (format.isNotEmpty()) addAll(listOf("--format", format))
        if (noColor) add("--no-color")
        if (noPager) add("--no-pager")
        profiles.forEach { addAll(listOf("-p", it)) }
        addAll(args)
    }
}

/** The folder of [module], its first content root, or null when it has none. */
internal fun moduleFolder(module: Module): String? {
    return runReadActionBlocking { ModuleRootManager.getInstance(module).contentRoots.firstOrNull()?.path }
}

/**
 * The command line of a `robotcode` command, with the interpreter of [module] in its folder, inside its distribution
 * for a WSL interpreter, and, without [profiles], the profiles selected for [module]; without [module], with those of
 * the project's first module. It throws [CantRunException] with the text of the result when that interpreter is not
 * usable.
 */
fun Project.buildRobotCodeCommandLine(
    args: Array<String> = arrayOf(),
    profiles: Array<String>? = null,
    extraArgs: Array<String> = RobotCodePersonalConfiguration.getInstance(this).extraArgsList.toTypedArray(),
    format: String = "",
    noColor: Boolean = true,
    noPager: Boolean = true,
    module: Module? = null
): GeneralCommandLine {
    val target = module ?: firstModule ?: throw CantRunException(EnvironmentResult.NoInterpreter.message)
    val environment = robotCodeEnvironment
    val interpreter = environment.interpreterOf(target)
    val state = environment.stateOf(target)
    if (!state.isUsable) {
        throw CantRunException(state.messageFor(environment.ownerOf(target)))
    }
    val selected = profiles?.toList() ?: RobotCodePersonalConfiguration.getInstance(this).profilesOf(target)
    val arguments = robotCodeArguments(extraArgs.toList(), format, noColor, noPager, selected, args.toList())
    val folder = moduleFolder(target) ?: this.basePath

    val sdk = PythonSdkUtil.findPythonSdk(target)
    val wsl = if (interpreter.kind == InterpreterKind.WSL) wslInterpreterOf(sdk) else null
    val mapper = wslPathMapperOf(target)
    if (wsl != null && mapper != null) {
        val notCopied = EnvironmentResult.WslBundledFilesNotCopied(wsl.distribution.msId)
        val copy = environment.wslSetupOf(interpreter)?.bundledPath
            ?: throw CantRunException(notCopied.messageFor(environment.ownerOf(target)))
        val command = listOf(wsl.interpreterPath) +
            wslRobotCodeArguments("$copy/tool/robotcode", mapper.pathMappingOptions, arguments)
        return try {
            wslCommandLine(wsl.distribution, command, folder, this)
        } catch (e: CantRunException) {
            throw e
        } catch (e: ExecutionException) {
            throw CantRunException(e.message ?: e.javaClass.simpleName, e)
        }
    }

    return GeneralCommandLine(
        interpreter.homePath,
        "-u",
        "-X",
        "utf8",
        RobotCodeHelpers.robotCodePath.pathString,
        *arguments.toTypedArray()
    ).withWorkDirectory(folder).withCharset(Charsets.UTF_8)
}

/**
 * Announces that RobotCode settings changed, applied on a settings page or loaded from the stored state; the restart
 * manager decides what the change needs.
 */
fun interface RobotCodeSettingsListener {
    fun settingsChanged()

    companion object {
        @Topic.ProjectLevel
        val TOPIC = Topic(RobotCodeSettingsListener::class.java, Topic.BroadcastDirection.NONE)
    }
}

fun Project.publishRobotCodeSettingsChanged() {
    messageBus.syncPublisher(RobotCodeSettingsListener.TOPIC).settingsChanged()
}

// The platform cancels the scope when the project closes or the plugin is unloaded.
@Service(Service.Level.PROJECT)
private class RobotCodeRestartManager(private val project: Project, private val scope: CoroutineScope) {
    companion object {
        private const val DEBOUNCE_DELAY = 500L
    }
    
    // one restart at a time, in the order they were requested
    @OptIn(ExperimentalCoroutinesApi::class)
    private val restartDispatcher = Dispatchers.IO.limitedParallelism(1)
    
    @Volatile
    private var refreshJob: Job? = null
    
    // whether the pending restart also runs a full discovery
    @Volatile
    private var discoveryRequested = false
    
    // what each running server got, by the name of its module ("" for a server of the whole project), and what the
    // last full discovery of each module got, by the module's name
    private val serverSnapshots = ConcurrentHashMap<String, ServerSnapshot>()
    
    private val discoverySnapshots = ConcurrentHashMap<String, DiscoverySnapshot>()
    
    @Volatile
    private var settingsJob: Job? = null
    
    val decisions = AtomicInteger()
    
    // The restart waits for the check and starts the server itself. A reset also checks the interpreters of run
    // configurations again that were not usable.
    private suspend fun restart(reset: Boolean, discovery: Boolean) {
        val environment = project.robotCodeEnvironment
        if (reset) {
            environment.checkAgainNotUsable()
            environment.checkAgainEveryInterpreter()
        } else {
            environment.awaitRunningChecks()
        }
        project.langServerManager.restart()
        if (discovery) {
            project.testManger.refreshDebounced()
        }
    }
    
    @Synchronized
    fun restartDebounced(reset: Boolean = false, discovery: Boolean = true) {
        if (!project.isOpen || project.isDisposed) {
            return
        }
        
        // a restart that a newer one replaces passes on its request for a discovery
        val runDiscovery = discovery || (refreshJob?.isActive == true && discoveryRequested)
        refreshJob?.cancel()
        discoveryRequested = runDiscovery
        val manager = project.langServerManager
        manager.restartPending = true
        
        // a restart that a newer one replaced leaves the pending state to the newer one
        val job = scope.launch(restartDispatcher, start = CoroutineStart.LAZY) {
            try {
                delay(DEBOUNCE_DELAY)
                if (project.isOpen && !project.isDisposed) {
                    restart(reset, runDiscovery)
                }
            } finally {
                if (refreshJob === coroutineContext[Job]) {
                    refreshJob = null
                    // through the manager taken at the request: a project can count as disposed and be used again,
                    // as the light project of the platform's tests between two tests
                    manager.restartPending = false
                }
            }
        }
        refreshJob = job
        job.start()
    }
    
    fun serverStarted(module: Module?, snapshot: ServerSnapshot?) {
        val key = module?.name.orEmpty()
        if (snapshot == null) serverSnapshots.remove(key) else serverSnapshots[key] = snapshot
    }

    // the modules whose running server got something else than it would get now; null stands for a server of the
    // whole project
    private fun changedServers(): List<Module?> {
        val modules = ModuleManager.getInstance(project)
        return serverSnapshots.mapNotNull { (key, old) ->
            val module = if (key.isEmpty()) null else modules.findModuleByName(key) ?: return@mapNotNull null
            if (serverChanged(old, project.serverSnapshot(module))) listOf(module) else null
        }.flatten()
    }
    
    fun discoveryRan(module: Module, snapshot: DiscoverySnapshot) {
        discoverySnapshots[module.name] = snapshot
    }

    fun forget(module: Module) {
        serverSnapshots.remove(module.name)
        discoverySnapshots.remove(module.name)
    }

    // the modules with a usable interpreter whose last full discovery got something else than it would get now
    private fun changedDiscoveries(): List<Module> {
        val modules = ModuleManager.getInstance(project)
        val environment = project.robotCodeEnvironment
        return discoverySnapshots.mapNotNull { (name, old) ->
            val module = modules.findModuleByName(name) ?: return@mapNotNull null
            module.takeIf {
                environment.stateOf(it).isUsable &&
                    decideRestart(null, null, old, project.discoverySnapshot(it)).discovery
            }
        }
    }
    
    @Synchronized
    fun settingsChanged() {
        if (!project.isOpen || project.isDisposed) {
            return
        }
        settingsJob?.cancel()
        settingsJob = scope.launch(restartDispatcher) {
            delay(DEBOUNCE_DELAY)
            decide()
        }
    }
    
    // Only the servers and the discoveries whose inputs changed run again. Without a usable interpreter the environment
    // check starts a server or a discovery once it is usable, and with "Disable extension" the switch does.
    private suspend fun decide() {
        decisions.incrementAndGet()
        project.robotCodeEnvironment.awaitRunningChecks()
        if (project.isRobotCodeDisabled) {
            return
        }
        val changed = changedServers()
        val discoveries = changedDiscoveries()
        if (null in changed) {
            // the server of the whole project; the restart path joins this restart with one that a configuration file
            // requested
            restartDebounced(discovery = discoveries.isNotEmpty())
            return
        }
        changed.filterNotNull().forEach { project.langServerManager.restartModule(it) }
        if (discoveries.isNotEmpty()) {
            project.testManger.refreshDebounced(discoveries)
        }
    }
}

fun Project.restartAll(reset: Boolean = false) {
    // settings for new projects start nothing, and neither does a project with "Disable extension"
    if (isDefault || isRobotCodeDisabled) {
        return
    }
    // the restart actions also undo a disable in the Language Servers tool window
    if (reset) {
        langServerManager.enableForSession()
    }
    this.service<RobotCodeRestartManager>().restartDebounced(reset)
}

/**
 * Restarts the language server alone, debounced like [restartAll].
 */
fun Project.restartLanguageServer() {
    if (isDefault || isRobotCodeDisabled) {
        return
    }
    this.service<RobotCodeRestartManager>().restartDebounced(discovery = false)
}

internal fun Project.recordServerSnapshot(module: Module? = null) {
    this.service<RobotCodeRestartManager>().serverStarted(module, serverSnapshot(module))
}

/** Forgets what the server and the discovery of [module] got, as their next start gets something new anyway. */
internal fun Project.forgetSnapshots(module: Module) {
    this.service<RobotCodeRestartManager>().forget(module)
}

internal fun Project.recordDiscoverySnapshot(module: Module, commandLine: GeneralCommandLine) {
    this.service<RobotCodeRestartManager>().discoveryRan(module, DiscoverySnapshot(commandLine))
}

/** The number of decisions that settings changes led to. */
internal val Project.restartDecisions: Int
    @VisibleForTesting get() = this.service<RobotCodeRestartManager>().decisions.get()

/**
 * Passes changes of the RobotCode settings to the restart manager.
 */
class RobotCodeSettingsRestartListener(private val project: Project) : RobotCodeSettingsListener {
    override fun settingsChanged() {
        if (!project.isDefault) {
            project.service<RobotCodeRestartManager>().settingsChanged()
        }
    }
}
