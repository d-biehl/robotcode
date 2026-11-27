package dev.robotcode.robotcode4ij.lsp

import com.intellij.openapi.Disposable
import com.intellij.openapi.application.runReadActionBlocking
import com.intellij.openapi.application.smartReadAction
import com.intellij.openapi.components.Service
import com.intellij.openapi.components.service
import com.intellij.openapi.diagnostic.thisLogger
import com.intellij.openapi.fileEditor.FileEditorManager
import com.intellij.openapi.module.Module
import com.intellij.openapi.module.ModuleManager
import com.intellij.openapi.project.Project
import com.intellij.openapi.roots.ModuleRootManager
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.platform.ide.progress.withBackgroundProgress
import com.redhat.devtools.lsp4ij.LanguageServerItem
import com.redhat.devtools.lsp4ij.LanguageServerManager
import com.redhat.devtools.lsp4ij.ServerStatus
import com.redhat.devtools.lsp4ij.server.Lease
import dev.robotcode.robotcode4ij.EnvironmentState
import dev.robotcode.robotcode4ij.PythonInterpreter
import dev.robotcode.robotcode4ij.RobotCodeBundle
import dev.robotcode.robotcode4ij.RobotCodeEnvironmentListener
import dev.robotcode.robotcode4ij.containsRobotFrameworkFiles
import dev.robotcode.robotcode4ij.detectRobotModules
import dev.robotcode.robotcode4ij.editor.updateRobotCodeStatusBar
import dev.robotcode.robotcode4ij.isRobotCodeDisabled
import dev.robotcode.robotcode4ij.restartAll
import dev.robotcode.robotcode4ij.robotCodeEnvironment
import dev.robotcode.robotcode4ij.testing.testManger
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.future.await
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import org.eclipse.lsp4j.WorkspaceFolder
import org.eclipse.lsp4j.services.LanguageServer
import org.jetbrains.annotations.VisibleForTesting
import java.util.concurrent.ConcurrentHashMap
import kotlin.time.Duration.Companion.seconds

/** What the manager asks LSP4IJ to do with the instances of the RobotCode server. */
internal interface InstanceOperations {
    fun start(root: WorkspaceFolder)
    fun stop(root: WorkspaceFolder)
    fun stopAll()
    fun status(root: WorkspaceFolder): ServerStatus
}

private class Lsp4ijInstanceOperations(private val project: Project) : InstanceOperations {
    private val id = RobotCodeLanguageServerManager.LANGUAGE_SERVER_ID
    private val manager get() = LanguageServerManager.getInstance(project)
    
    override fun start(root: WorkspaceFolder) {
        manager.start(id, root, LanguageServerManager.StartOptions().setForceStart(true))
    }
    
    // a stop of the plugin does not disable the server in LSP4IJ
    override fun stop(root: WorkspaceFolder) {
        manager.stop(id, root, LanguageServerManager.StopOptions().setWillDisable(false))
    }
    
    override fun stopAll() {
        manager.stop(id, LanguageServerManager.StopOptions().setWillDisable(false))
    }
    
    override fun status(root: WorkspaceFolder): ServerStatus {
        return manager.getServerStatus(id, root) ?: ServerStatus.none
    }
}

@Service(Service.Level.PROJECT)
class RobotCodeLanguageServerManager(private val project: Project, private val scope: CoroutineScope) : Disposable {
    companion object {
        const val LANGUAGE_SERVER_ID = "RobotCode"
        private val CLEAR_CACHE_TIMEOUT = 30.seconds
    }
    
    // the keep-alive leases of the servers that started in this session, by the name of the server's module and "" for
    // a server of the whole project, so that LSP4IJ does not stop a server once its last file is closed, as the one
    // server of a project was kept
    private val leases = LinkedHashMap<String, Lease<LanguageServerItem>>()
    
    // the root of the instance of each module that was started, by the module's name, so that the instance of a module
    // that is removed from the project can still be stopped
    private val roots = ConcurrentHashMap<String, WorkspaceFolder>()
    
    // tests replace it to see the calls without starting servers
    @VisibleForTesting
    internal var operations: InstanceOperations = Lsp4ijInstanceOperations(project)
    
    /**
     * Keeps the server of [module], or without [module] the server of the whole project, running from now on, as its
     * client reports that it has started. LSP4IJ gives the server of the module through the module's folder.
     */
    internal fun serverStarted(module: Module?) {
        val key = module?.name.orEmpty()
        module?.let { RobotCodeModuleWorkspaceFolderStrategy.instanceRootOf(it) }?.let { roots[key] = it }
        val manager = LanguageServerManager.getInstance(project)
        val folder = module?.let {
            runReadActionBlocking { ModuleRootManager.getInstance(it).contentRoots.firstOrNull() }
        }
        val server = if (folder != null) {
            manager.getLanguageServer(LANGUAGE_SERVER_ID, folder)
        } else {
            manager.getLanguageServer(LANGUAGE_SERVER_ID)
        }
        server.thenAccept { item ->
            if (item != null) {
                synchronized(leases) {
                    if (key !in leases) {
                        leases[key] = item.keepAlive()
                    }
                }
            }
            project.updateRobotCodeStatusBar()
        }
        project.updateRobotCodeStatusBar()
    }
    
    // The project closes, and LSP4IJ disposes the instances: releasing their leases now would start their stop timers
    // on disposed instances.
    override fun dispose() {
        synchronized(leases) {
            leases.clear()
        }
    }
    
    private fun releaseLeases() {
        synchronized(leases) {
            leases.values.forEach { it.dispose() }
            leases.clear()
        }
    }
    
    // the modules with a lease, in the order their servers started
    private fun modulesWithLeases(): List<Module> {
        val modules = ModuleManager.getInstance(project)
        return synchronized(leases) { leases.keys.toList() }.mapNotNull { modules.findModuleByName(it) }
    }
    
    /**
     * The running servers of the modules, for requests to every server such as clearing the cache: the server that each
     * runs now, as a lease keeps the item of the start it was taken at.
     */
    private suspend fun runningServers(): List<LanguageServer> {
        val running = modulesWithLeases().filter { statusOf(it) == ServerStatus.started }.map { it.name }
        val started = synchronized(leases) { leases.filterKeys { it in running }.values.toList() }
        return started.mapNotNull { lease ->
            try {
                lease.get().initializedServer.await()
            } catch (e: Exception) {
                // a server that stopped since is left out
                currentCoroutineContext().ensureActive()
                thisLogger().debug("A language server stopped before its cache could be cleared", e)
                null
            }
        }
    }
    
    /**
     * Stops the server of the module named [name], which was removed from the project, and releases its lease, so that
     * it does not keep running.
     */
    internal fun moduleRemoved(name: String) {
        failedStarts.remove(name)
        roots.remove(name)?.let { operations.stop(it) }
        synchronized(leases) { leases.remove(name) }?.dispose()
    }
    
    /** Starts the servers of [modules], which were added to the project, that contain Robot Framework files. */
    internal fun modulesAdded(modules: Collection<Module>) {
        if (project.isRobotCodeDisabled || isDisabledForSession) {
            return
        }
        scope.launch {
            val detected = project.detectRobotModules()
            modules.filter { it in detected }.forEach { startModule(it) }
        }
    }
    
    // the modules whose server failed to start, by name, and "" for a server of the whole project
    private val failedStarts: MutableSet<String> = ConcurrentHashMap.newKeySet()
    
    /**
     * Set when a start of the server of the whole project failed. LSP4IJ then does not start that server on its own,
     * for example for an editor that needs it, until a start through this manager clears it.
     */
    val isStartBlocked: Boolean
        get() = isStartBlocked(null)
    
    /** Whether a start of the server of [module], or without [module] of the project, failed, see [isStartBlocked]. */
    fun isStartBlocked(module: Module?): Boolean = module?.name.orEmpty() in failedStarts
    
    fun reportStartFailure(module: Module? = null) {
        failedStarts.add(module?.name.orEmpty())
    }
    
    internal fun allowStart() {
        failedStarts.clear()
    }
    
    /**
     * Set when LSP4IJ disables the server, from the Language Servers tool window or after repeated failed starts. It
     * lasts until the server is restarted with the restart actions, and does not change "Disable extension".
     */
    @Volatile
    var isDisabledForSession = false
        private set
    
    fun disableForSession() {
        isDisabledForSession = true
    }
    
    fun enableForSession() {
        isDisabledForSession = false
    }
    
    /**
     * Starts the server of each module that contains Robot Framework files, as when the project is opened, and clears
     * the failed starts. A module whose interpreter has no result yet is checked, and the result starts its server.
     */
    fun start() {
        allowStart()
        if (project.isRobotCodeDisabled || isDisabledForSession) {
            return
        }
        scope.launch {
            project.detectRobotModules().forEach { startModule(it) }
        }
    }
    
    // the start at project opening and the result of a check both start a module: one start is enough
    private val startLock = Any()
    
    /**
     * Starts the server of [module] while its interpreter is usable and it does not run yet, and checks the interpreter
     * without a result.
     */
    private fun startModule(module: Module) {
        val environment = project.robotCodeEnvironment
        val interpreter = environment.interpreterOf(module)
        val state = environment.state(interpreter)
        if (state == EnvironmentState.Unknown) {
            environment.requestCheck(interpreter)
            return
        }
        val root = RobotCodeModuleWorkspaceFolderStrategy.instanceRootOf(module)
        if (!state.isUsable || root == null || project.isRobotCodeDisabled || isDisabledForSession) {
            return
        }
        synchronized(startLock) {
            if (!isRunning(module)) {
                roots[module.name] = root
                operations.start(root)
            }
        }
    }
    
    /** Stops the servers of all modules. */
    fun stop() {
        releaseLeases()
        operations.stopAll()
    }
    
    private fun stopModule(module: Module) {
        val root = RobotCodeModuleWorkspaceFolderStrategy.instanceRootOf(module) ?: return
        operations.stop(root)
    }
    
    fun restart() {
        thisLogger().info("Restarting language server")
        stop()
        start()
    }
    
    /** Restarts the server of [module] alone, for example with a new interpreter of the module. */
    fun restartModule(module: Module) {
        thisLogger().info("Restarting the language server of module ${module.name}")
        failedStarts.remove(module.name)
        stopModule(module)
        startModule(module)
    }
    
    /**
     * Checks the interpreter of [module] again, as Retry in the banner of one of its files does; a usable result starts
     * the servers of the modules with that interpreter, also after a failed start.
     */
    fun retry(module: Module) {
        failedStarts.remove(module.name)
        enableForSession()
        project.robotCodeEnvironment.checkAgain(project.robotCodeEnvironment.interpreterOf(module))
    }
    
    /** The status of the server of [module], [ServerStatus.none] when it has none. */
    fun statusOf(module: Module): ServerStatus {
        val root = RobotCodeModuleWorkspaceFolderStrategy.instanceRootOf(module) ?: return ServerStatus.none
        return operations.status(root)
    }
    
    /**
     * The module whose server the status bar and Show Language Server Log show: the module of [selected], the file in
     * the selected editor, while it has a server, and otherwise the module of the server that started first.
     */
    fun shownModule(
        selected: VirtualFile? = FileEditorManager.getInstance(project).selectedFiles.firstOrNull()
    ): Module? {
        val module = selected?.let { RobotCodeModuleWorkspaceFolderStrategy.servingModule(it, project) }
        if (module != null && statusOf(module) != ServerStatus.none) {
            return module
        }
        return modulesWithLeases().firstOrNull { statusOf(it) == ServerStatus.started } ?: module
    }
    
    private fun isRunning(module: Module): Boolean {
        return statusOf(module).let { it == ServerStatus.starting || it == ServerStatus.started }
    }
    
    /**
     * Clears the analysis cache of every running server, then restarts the servers, which checks the environment again.
     */
    fun clearCacheAndRestart() {
        scope.launch {
            withBackgroundProgress(project, RobotCodeBundle.message("languageServer.clearCache.progress")) {
                // only the running servers: getLanguageServers() would start the stopped ones
                runningServers().forEach { clearCache(it) }
                project.restartAll(reset = true)
            }
        }
    }
    
    private suspend fun clearCache(server: LanguageServer) {
        try {
            val cleared = withTimeoutOrNull(CLEAR_CACHE_TIMEOUT) {
                (server as? RobotCodeServerApi)?.clearCache()?.await()
                true
            }
            if (cleared == null) {
                thisLogger().warn("The language server did not clear its cache within $CLEAR_CACHE_TIMEOUT")
            }
        } catch (e: Exception) {
            // ends a cancelled coroutine; a failed or cancelled request is only logged
            currentCoroutineContext().ensureActive()
            thisLogger().warn("The language server could not clear its cache", e)
        }
    }
    
    /** The status of the servers: started when one of them is, else starting when one is, else that of the first. */
    val status: ServerStatus?
        get() {
            val statuses = ModuleManager.getInstance(project).modules.map { statusOf(it) }
            return listOf(ServerStatus.started, ServerStatus.starting).firstOrNull { it in statuses }
                ?: LanguageServerManager.getInstance(project).getServerStatus(LANGUAGE_SERVER_ID)
        }
    
    val isRunning: Boolean
        get() = status == ServerStatus.starting || status == ServerStatus.started
    
    /** Set from the moment a restart is requested until it is done; the restart starts the server itself. */
    @Volatile
    internal var restartPending = false
    
    /**
     * Follows the result of an interpreter's check: in a Robot Framework project, a usable result starts the servers and
     * the discoveries of the modules with that interpreter that contain Robot Framework files; any other result stops
     * the servers of the modules with that interpreter.
     */
    internal fun environmentChanged(interpreter: PythonInterpreter, state: EnvironmentState) {
        val environment = project.robotCodeEnvironment
        if (restartPending || project.isRobotCodeDisabled) {
            return
        }
        val modules = ModuleManager.getInstance(project).modules.filter { environment.interpreterOf(it) == interpreter }
        when {
            state.isUsable -> if (environment.isRobotProject) {
                scope.launch {
                    smartReadAction(project) { modules.filter { containsRobotFrameworkFiles(it) } }
                        .filterNot { isRunning(it) }
                        .forEach { startModule(it) }
                }
                project.testManger.refreshDebounced(modules)
            }
            
            state is EnvironmentState.Checked || state is EnvironmentState.Failed -> {
                modules.filter { isRunning(it) }.forEach { stopModule(it) }
            }
        }
    }
}

/**
 * Passes the changes of the environment check to the language server manager.
 */
class RobotCodeLanguageServerEnvironmentListener(private val project: Project) : RobotCodeEnvironmentListener {
    override fun stateChanged(interpreter: PythonInterpreter, state: EnvironmentState) {
        project.langServerManager.environmentChanged(interpreter, state)
    }
}

val Project.langServerManager: RobotCodeLanguageServerManager
    get() {
        return this.service<RobotCodeLanguageServerManager>()
    }
