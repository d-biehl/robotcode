package dev.robotcode.robotcode4ij.testing

import com.intellij.codeInsight.daemon.DaemonCodeAnalyzer
import com.intellij.execution.CantRunException
import com.intellij.execution.ExecutionException
import com.intellij.execution.configurations.GeneralCommandLine
import com.intellij.execution.process.CapturingProcessAdapter
import com.intellij.execution.process.OSProcessHandler
import com.intellij.execution.process.ProcessOutput
import com.intellij.notification.Notification
import com.intellij.notification.NotificationAction
import com.intellij.notification.NotificationGroupManager
import com.intellij.notification.NotificationType
import com.intellij.openapi.Disposable
import com.intellij.openapi.application.readAction
import com.intellij.openapi.application.runReadActionBlocking
import com.intellij.openapi.application.smartReadAction
import com.intellij.openapi.components.Service
import com.intellij.openapi.components.service
import com.intellij.openapi.diagnostic.thisLogger
import com.intellij.openapi.editor.EditorFactory
import com.intellij.openapi.editor.event.DocumentEvent
import com.intellij.openapi.editor.event.DocumentListener
import com.intellij.openapi.fileEditor.FileDocumentManager
import com.intellij.openapi.fileEditor.FileEditorManager
import com.intellij.openapi.fileTypes.FileTypeManager
import com.intellij.openapi.fileTypes.FileTypeRegistry
import com.intellij.openapi.module.Module
import com.intellij.openapi.module.ModuleManager
import com.intellij.openapi.module.ModuleUtilCore
import com.intellij.openapi.project.Project
import com.intellij.openapi.project.ProjectLocator
import com.intellij.openapi.roots.ProjectFileIndex
import com.intellij.openapi.util.text.StringUtil
import com.intellij.openapi.vfs.AsyncFileListener
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.openapi.vfs.VirtualFileManager
import com.intellij.openapi.vfs.newvfs.events.VFileContentChangeEvent
import com.intellij.openapi.vfs.newvfs.events.VFileCopyEvent
import com.intellij.openapi.vfs.newvfs.events.VFileCreateEvent
import com.intellij.openapi.vfs.newvfs.events.VFileEvent
import com.intellij.openapi.vfs.newvfs.events.VFileMoveEvent
import com.intellij.openapi.vfs.newvfs.events.VFilePropertyChangeEvent
import com.intellij.platform.ide.progress.withBackgroundProgress
import com.intellij.psi.PsiDirectory
import com.intellij.psi.PsiDocumentManager
import com.intellij.psi.PsiElement
import com.intellij.psi.util.elementType
import com.intellij.psi.util.startOffset
import com.intellij.util.PathUtil
import dev.robotcode.robotcode4ij.EnvironmentState
import dev.robotcode.robotcode4ij.PythonInterpreter
import dev.robotcode.robotcode4ij.RobotCodeBundle
import dev.robotcode.robotcode4ij.RobotCodeEnvironmentListener
import dev.robotcode.robotcode4ij.RobotSuiteFileType
import dev.robotcode.robotcode4ij.buildRobotCodeCommandLine
import dev.robotcode.robotcode4ij.configuration.selectionCheck
import dev.robotcode.robotcode4ij.configuration.unknownSelectedProfiles
import dev.robotcode.robotcode4ij.containsRobotFrameworkFiles
import dev.robotcode.robotcode4ij.firstModule
import dev.robotcode.robotcode4ij.isRobotCodeDisabled
import dev.robotcode.robotcode4ij.listeners.ownsEvent
import dev.robotcode.robotcode4ij.moduleFolder
import dev.robotcode.robotcode4ij.psi.IRobotFrameworkElementType
import dev.robotcode.robotcode4ij.psi.RobotSuiteFile
import dev.robotcode.robotcode4ij.recordDiscoverySnapshot
import dev.robotcode.robotcode4ij.robotCodeEnvironment
import dev.robotcode.robotcode4ij.robotSettings
import dev.robotcode.robotcode4ij.rootPythonPath
import dev.robotcode.robotcode4ij.wslPathMapperOf
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.Job
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.serialization.json.Json
import org.jetbrains.annotations.TestOnly
import org.jetbrains.annotations.VisibleForTesting
import java.io.IOException
import java.net.URI
import java.nio.file.Paths
import java.util.concurrent.ConcurrentHashMap

private const val POLL_MILLIS = 100L

/**
 * Runs a discovery process with [stdin] as its input and returns its output. A cancelled coroutine ends the process.
 * [started] gets the process as soon as it runs.
 */
internal suspend fun runDiscoveryProcess(
    commandLine: GeneralCommandLine,
    stdin: String,
    started: (Process) -> Unit = {}
): ProcessOutput {
    val output = ProcessOutput()
    val handler = OSProcessHandler(commandLine)
    started(handler.process)
    handler.addProcessListener(CapturingProcessAdapter(output))
    try {
        handler.processInput.bufferedWriter(Charsets.UTF_8).use { it.write(stdin) }
    } catch (_: IOException) {
        // a process that ends before it reads its input reports the reason through its exit code and output
    }
    handler.startNotify()
    try {
        while (!handler.waitFor(POLL_MILLIS)) {
            currentCoroutineContext().ensureActive()
        }
    } finally {
        if (!handler.isProcessTerminated) {
            handler.destroyProcess()
        }
    }
    return output
}

/**
 * The discoveries that a set of file events needs: the full discoveries of the modules named [modules], and the
 * discoveries of single files by URI.
 */
internal data class DiscoveryWork(val modules: Set<String>, val files: Set<String>) {
    val isEmpty: Boolean
        get() = modules.isEmpty() && files.isEmpty()
}

// URIs of the same file can differ in their spelling; the path decides
private fun uriPath(uri: String): String = try {
    URI.create(uri).path ?: uri
} catch (_: IllegalArgumentException) {
    uri
}

/** The result of the last successful full discovery of a module, with the later discoveries of its single files. */
internal class ModuleDiscovery(
    val items: Array<RobotCodeTestItem>,
    // whether the module's Robot Framework version supports `--parseinclude` (RF >= 6.1)
    val supportsParseInclude: Boolean,
    // the problems that discovery reports, by the path of the file's URI
    val diagnostics: Map<String, List<DiscoverDiagnostic>>
) {
    /** The name of the top-level suite, as the runs take it. */
    val topLevelSuite: String?
        get() = items.firstOrNull()?.children?.firstOrNull()?.longname
}

/**
 * The discovered tests of the project, one model per module, as each workspace folder has its own in VS Code.
 * Discoveries run one at a time on the service's scope, and a module's model is an immutable tree that only a
 * successful discovery replaces, so run markers and context runs always see one complete result.
 */
@Service(Service.Level.PROJECT)
class RobotCodeTestManager(private val project: Project, private val scope: CoroutineScope) : Disposable,
                                                                                              DocumentListener,
                                                                                              AsyncFileListener {
    companion object {
        private const val DEBOUNCE_DELAY = 1000L
        private const val ERROR_LINES = 5
        private const val NOTIFICATION_GROUP = "RobotCode"
    }
    
    // one discovery at a time
    @OptIn(ExperimentalCoroutinesApi::class)
    private val discoveryDispatcher = Dispatchers.IO.limitedParallelism(1)
    
    // the pending and running discoveries of single files, by URI
    private val fileJobs = ConcurrentHashMap<String, Job>()
    
    @Volatile
    private var fullJob: Job? = null
    
    // the modules whose full discovery is pending or running, by name; a module leaves it when its discovery is done
    private val pendingModules = LinkedHashSet<String>()
    
    // the model of each module, by the module's name
    private val discoveries = ConcurrentHashMap<String, ModuleDiscovery>()
    
    // the notification of the last failure of each module's discovery, and its text, by the module's name
    private class Failure(val notification: Notification, val text: String)
    
    private val failures = ConcurrentHashMap<String, Failure>()
    
    /** The discovered items of every module, in the order of the modules. */
    val testItems: Array<RobotCodeTestItem>
        get() {
            val models = modelsInOrder()
            return models.singleOrNull()?.items ?: models.flatMap { it.items.asList() }.toTypedArray()
        }
    
    /** The discovered items of [module], or without [module] those of every module. */
    fun testItemsOf(module: Module?): Array<RobotCodeTestItem> {
        return if (module == null) testItems else discoveries[module.name]?.items ?: arrayOf()
    }
    
    /**
     * Whether the Robot Framework version of [module], or without [module] of the module discovered first, supports
     * `--parseinclude` (RF >= 6.1), as the last full discovery of the module found it.
     */
    fun supportsParseInclude(module: Module?): Boolean {
        val model = if (module == null) modelsInOrder().firstOrNull() else discoveries[module.name]
        return model?.supportsParseInclude ?: false
    }
    
    private fun modelsInOrder(): List<ModuleDiscovery> {
        return ModuleManager.getInstance(project).modules.mapNotNull { discoveries[it.name] }
    }
    
    // The module that the file of [uri] belongs to, the inner one of nested content roots; null for a file outside
    // every module and for a file that is not in the local file system, as in the light tests.
    private fun moduleOfUri(uri: String): Module? {
        val file = try {
            LocalFileSystem.getInstance().findFileByNioFile(Paths.get(URI(uri)))
        } catch (_: Exception) {
            null
        } ?: return null
        return runReadActionBlocking { ModuleUtilCore.findModuleForFile(file, project) }
    }
    
    // The name of the module whose model holds the items of the file of [uri]: the module the file belongs to, as the
    // discovery of an outer module also finds the files of an inner one; without such a module, the first model that
    // knows the file.
    private fun moduleNameOf(uri: String): String? {
        moduleOfUri(uri)?.let { return it.name }
        return discoveries.entries.firstOrNull { findTestItem(it.value.items, uri) != null }?.key
    }
    
    // the name of [module], or without [module] of the project's first module
    private fun keyOf(module: Module?): String? = (module ?: project.firstModule)?.name
    
    internal val failureNotification: Notification?
        @VisibleForTesting get() = keyOf(null)?.let { failures[it]?.notification }
    
    @VisibleForTesting
    internal fun failureNotificationOf(module: Module): Notification? = failures[module.name]?.notification
    
    init {
        EditorFactory.getInstance().eventMulticaster.addDocumentListener(this, this)
        VirtualFileManager.getInstance().addAsyncFileListener(this, this)
    }
    
    override fun dispose() {
    }
    
    override fun documentChanged(event: DocumentEvent) {
        val file = FileDocumentManager.getInstance().getFile(event.document) ?: return
        if (file.fileType != RobotSuiteFileType || project !in ProjectLocator.getInstance().getProjectsForFile(file)) {
            return
        }
        if (findTestItem(file.uri) != null) {
            requestFile(file.uri)
        } else {
            ModuleUtilCore.findModuleForFile(file, project)?.let { refreshDebounced(listOf(it)) }
        }
    }
    
    override fun prepareChange(events: List<VFileEvent>): AsyncFileListener.ChangeApplier? {
        val work = discoveryWork(events)
        if (work.isEmpty) {
            return null
        }
        return object : AsyncFileListener.ChangeApplier {
            override fun afterVfsChange() {
                val manager = ModuleManager.getInstance(project)
                if (work.modules.isNotEmpty()) {
                    refreshDebounced(work.modules.mapNotNull { manager.findModuleByName(it) })
                }
                work.files.forEach { requestFile(it) }
            }
        }
    }
    
    /**
     * The discoveries that [events] need, decided before the change, while deleted files still exist. A content change
     * of a known suite file needs the discovery of that file; creating, deleting, moving or renaming suite files or
     * folders needs the full discovery of the modules they belong to, before and after a move. Events of other projects
     * and of files outside every module need nothing.
     */
    internal fun discoveryWork(events: List<VFileEvent>): DiscoveryWork {
        val modules = linkedSetOf<String>()
        val files = linkedSetOf<String>()
        for (event in events) {
            if (event is VFilePropertyChangeEvent && event.propertyName != VirtualFile.PROP_NAME) {
                continue
            }
            if (!(isSuiteEvent(event) || isFolderEvent(event)) || !project.ownsEvent(event)) {
                continue
            }
            val file = event.file
            if (event is VFileContentChangeEvent && file != null && findTestItem(file.uri) != null) {
                files.add(file.uri)
            } else {
                modulesOf(event).mapTo(modules) { it.name }
            }
        }
        // a full discovery of a module also discovers its files again
        files.removeAll { uri -> moduleNameOf(uri)?.let { it in modules } == true }
        return DiscoveryWork(modules, files)
    }
    
    // the modules that the file of [event] belongs to, before the change and, for a move or a copy, at its new place
    private fun modulesOf(event: VFileEvent): List<Module> {
        val places = listOfNotNull(
            event.file?.takeIf { it.isValid && event !is VFileCopyEvent },
            (event as? VFileCreateEvent)?.parent,
            (event as? VFileMoveEvent)?.newParent,
            (event as? VFileCopyEvent)?.newParent
        )
        return places.mapNotNull { ModuleUtilCore.findModuleForFile(it, project) }.distinct()
    }
    
    private fun isSuiteEvent(event: VFileEvent): Boolean {
        val names = listOfNotNull(
            PathUtil.getFileName(event.path),
            (event as? VFilePropertyChangeEvent)?.newValue as? String,
            (event as? VFileCopyEvent)?.newChildName
        )
        return names.any { FileTypeRegistry.getInstance().getFileTypeByFileName(it) == RobotSuiteFileType }
    }
    
    // folders that the project excludes or the IDE ignores, such as `.git` or `__pycache__`, do not count
    private fun isFolderEvent(event: VFileEvent): Boolean {
        val index = ProjectFileIndex.getInstance(project)
        if (event is VFileCreateEvent) {
            return event.isDirectory && !FileTypeManager.getInstance().isFileIgnored(event.childName) &&
                !index.isExcluded(event.parent)
        }
        val file = event.file ?: return false
        return file.isDirectory && !index.isExcluded(file)
    }
    
    fun refreshDebounced(file: VirtualFile) {
        requestFile(file.uri)
    }
    
    @Synchronized
    private fun requestFile(uri: String) {
        if (!project.isOpen || project.isDisposed) {
            return
        }
        fileJobs.remove(uri)?.cancel()
        val job = scope.launch(discoveryDispatcher, start = CoroutineStart.LAZY) {
            try {
                delay(DEBOUNCE_DELAY)
                discoverFile(uri)
            } finally {
                fileJobs.remove(uri, coroutineContext[Job])
            }
        }
        fileJobs[uri] = job
        job.start()
    }
    
    /**
     * Requests the full discoveries of [modules], or without [modules] of every module, after a short delay. It cancels
     * a running full discovery, whose modules stay requested, and the pending discoveries of the single files of
     * these modules.
     */
    @Synchronized
    fun refreshDebounced(modules: Collection<Module>? = null) {
        if (!project.isOpen || project.isDisposed) {
            return
        }
        val requested = (modules ?: ModuleManager.getInstance(project).modules.asList()).map { it.name }
        if (requested.isEmpty()) {
            return
        }
        pendingModules.addAll(requested)
        fileJobs.entries.filter { moduleNameOf(it.key) in requested }.forEach { it.value.cancel() }
        fullJob?.cancel()
        fullJob = scope.launch(discoveryDispatcher) {
            delay(DEBOUNCE_DELAY)
            while (true) {
                val name = synchronized(this@RobotCodeTestManager) { pendingModules.firstOrNull() } ?: break
                ModuleManager.getInstance(project).findModuleByName(name)?.let { discoverModule(it) }
                // a newer request cancels this run under the same lock; the module then stays requested for it
                val done = synchronized(this@RobotCodeTestManager) {
                    isActive && pendingModules.remove(name)
                }
                if (!done) {
                    break
                }
            }
        }
    }
    
    // A usable result of the environment check and switching RobotCode on run discovery again; in a Robot Framework
    // project, an interpreter without a result is checked, and a usable result requests the discovery.
    private fun canDiscover(module: Module): Boolean {
        if (!project.isOpen || project.isDisposed || project.isRobotCodeDisabled) {
            return false
        }
        val environment = project.robotCodeEnvironment
        val interpreter = environment.interpreterOf(module)
        val state = environment.stateOf(module)
        if (state == EnvironmentState.Unknown && environment.isRobotProject) {
            environment.requestCheck(interpreter)
        }
        return state.isUsable
    }
    
    // A module of a project with several is discovered while it contains Robot Framework files; the only module is
    // discovered without waiting for the index, as the project was before.
    private suspend fun discoverModule(module: Module) {
        // before the interpreter, so that the interpreters of modules without Robot Framework files are not checked
        val single = ModuleManager.getInstance(project).modules.size == 1
        if (!single && !smartReadAction(project) { containsRobotFrameworkFiles(module) }) {
            forget(listOf(module.name))
            return
        }
        if (!canDiscover(module)) {
            return
        }
        val commandLine = try {
            project.fullDiscoveryCommandLine(module)
        } catch (_: CantRunException) {
            return
        }
        project.recordDiscoverySnapshot(module, commandLine)
        withBackgroundProgress(project, RobotCodeBundle.message("discovery.progress")) {
            runFullDiscovery(commandLine, module)
        }
    }
    
    /**
     * Runs a full discovery of [module], or without [module] of the project's first module, with [commandLine] and
     * replaces the module's model with its result. A failed or cancelled discovery leaves the model as it is.
     */
    internal suspend fun runFullDiscovery(commandLine: GeneralCommandLine, module: Module? = null) {
        val key = keyOf(module) ?: return
        thisLogger().info("Discovering the tests of the module $key")
        val result = discover(key, commandLine, openFiles(null)) ?: return
        discoveries[key] = ModuleDiscovery(
            result.items ?: arrayOf(), result.supportsParseInclude ?: false,
            result.diagnostics.orEmpty().mapKeys { uriPath(it.key) }
        )
        DaemonCodeAnalyzer.getInstance(project).restart("RobotCode test items refreshed")
    }
    
    private suspend fun discoverFile(uri: String) {
        val key = moduleNameOf(uri) ?: return
        val module = ModuleManager.getInstance(project).findModuleByName(key) ?: return
        val model = discoveries[key] ?: return
        if (!canDiscover(module)) {
            return
        }
        val suite = findTestItem(model.items, uri) ?: return
        val commandLine = try {
            project.buildRobotCodeCommandLine(
                fileDiscoveryArguments(
                    suite.longname, suite.relSource, model.supportsParseInclude, project.robotSettings,
                    project.rootPythonPath(module = module),
                    // the name of the top-level suite, as the runs take it
                    topLevelSuite = model.topLevelSuite
                ),
                format = "json",
                module = module
            )
        } catch (_: CantRunException) {
            return
        }
        thisLogger().info("Discovering the tests of $uri")
        val result = discover(key, commandLine, openFiles(uri)) ?: return
        
        // a file that no longer yields its suite with tests or tasks is left to a full discovery, as in VS Code
        val current = discoveries[key] ?: return
        val updated = findSuiteChildren(result.items, suite.id)
            ?.let { replaceSuiteChildren(current.items, suite.id, it) }
        if (updated == null) {
            refreshDebounced(listOf(module))
            return
        }
        val path = uriPath(uri)
        val problems = result.diagnostics.orEmpty().entries.firstOrNull { uriPath(it.key) == path }?.value
        val diagnostics = if (problems.isNullOrEmpty()) {
            current.diagnostics - path
        } else {
            current.diagnostics + (path to problems)
        }
        discoveries[key] = ModuleDiscovery(updated, current.supportsParseInclude, diagnostics)
        DaemonCodeAnalyzer.getInstance(project).restart("RobotCode test items refreshed for $uri")
    }
    
    // the text of the open editors, all of them or the one of [uri]
    private suspend fun openFiles(uri: String?): String {
        val texts = readAction {
            FileEditorManager.getInstance(project).openFiles.filter { uri == null || it.uri == uri }.mapNotNull { file ->
                FileDocumentManager.getInstance().getDocument(file)?.let { file.uri to it.text }
            }.toMap()
        }
        return Json.encodeToString(texts)
    }
    
    /**
     * Runs a discovery process of the module named [key] and decodes its output. A failure is logged and reported, and
     * gives null.
     */
    private suspend fun discover(key: String, commandLine: GeneralCommandLine, stdin: String): RobotCodeDiscoverResult? {
        val module = ModuleManager.getInstance(project).findModuleByName(key)
        val output = try {
            runDiscoveryProcess(commandLine, stdin)
        } catch (e: ExecutionException) {
            discoveryFailed(
                key, commandLine, null, RobotCodeBundle.message("discovery.failed.notStarted", e.message ?: "")
            )
            return null
        }
        if (output.exitCode != 0) {
            val lines = output.stderr.lines().filter { it.isNotBlank() }.take(ERROR_LINES).joinToString("\n")
            discoveryFailed(
                key, commandLine, output,
                lines.ifEmpty { RobotCodeBundle.message("discovery.failed.exitCode", output.exitCode.toString()) },
                module?.let { project.unknownSelectedProfiles(it) }.orEmpty()
            )
            return null
        }
        val result = try {
            // the sources of a module with a WSL interpreter are paths inside its distribution
            val decoded = decodeDiscoverResult(output.stdout)
            module?.let { project.wslPathMapperOf(it) }?.let { decoded.withSources(it::toIde) } ?: decoded
        } catch (e: IllegalArgumentException) {
            val text = RobotCodeBundle.message("discovery.failed.output", e.message ?: "")
            discoveryFailed(key, commandLine, output, text)
            return null
        }
        succeeded(key)
        return result
    }
    
    private fun discoveryFailed(
        key: String, commandLine: GeneralCommandLine, output: ProcessOutput?, text: String,
        unknownSelected: List<String> = emptyList()
    ) {
        thisLogger().warn(
            "Discovery failed: ${commandLine.commandLineString}\n" +
                (output?.let { "exit code: ${it.exitCode}\nstdout: ${it.stdout}\nstderr: ${it.stderr}" } ?: text)
        )
        ModuleManager.getInstance(project).findModuleByName(key)?.let { reportFailure(text, unknownSelected, it) }
    }
    
    /**
     * Shows one notification for a failure of the discovery of [module], or without [module] of the project's first
     * module: the same failure again shows nothing new, another one replaces it, and the failures of other modules stay.
     * A failure because the module's selection names profiles that its robot.toml does not define shows the
     * notification about the selection instead, which offers to fix it.
     */
    @VisibleForTesting
    internal fun reportFailure(text: String, unknownSelected: List<String> = emptyList(), module: Module? = null) {
        val target = module ?: project.firstModule ?: return
        if (unknownSelected.isNotEmpty()) {
            succeeded(target.name)
            project.selectionCheck.report(target, unknownSelected)
            return
        }
        val last = failures[target.name]
        if (last != null && last.text == text && !last.notification.isExpired) {
            return
        }
        last?.notification?.expire()
        val content = text.lines().joinToString("<br>") { StringUtil.escapeXmlEntities(it) }
        val title = if (ModuleManager.getInstance(project).modules.size > 1) {
            RobotCodeBundle.message("discovery.failed.titleOfModule", target.name)
        } else {
            RobotCodeBundle.message("discovery.failed.title")
        }
        val notification = NotificationGroupManager.getInstance().getNotificationGroup(NOTIFICATION_GROUP)
            .createNotification(title, content, NotificationType.ERROR)
        notification.addAction(NotificationAction.createSimpleExpiring(RobotCodeBundle.message("discovery.retry")) {
            refreshDebounced(listOf(target))
        })
        robotToml(target)?.let { file ->
            notification.addAction(NotificationAction.createSimple(RobotCodeBundle.message("discovery.openRobotToml")) {
                FileEditorManager.getInstance(project).openFile(file, true)
            })
        }
        failures[target.name] = Failure(notification, text)
        notification.notify(project)
    }
    
    /**
     * A successful discovery of [module], or without [module] of the first one, removes the notification of its last
     * failure.
     */
    @VisibleForTesting
    internal fun discoverySucceeded(module: Module? = null) {
        keyOf(module)?.let { succeeded(it) }
    }
    
    private fun succeeded(key: String) {
        failures.remove(key)?.notification?.expire()
    }
    
    // the robot.toml in the folder of [module]
    private fun robotToml(module: Module): VirtualFile? {
        val folder = moduleFolder(module) ?: return null
        return LocalFileSystem.getInstance().findFileByNioFile(Paths.get(folder, "robot.toml"))
    }
    
    /**
     * The messages of the problems that discovery reported for the file of [uri].
     */
    fun problems(uri: String): List<String> {
        val path = uriPath(uri)
        val models = moduleNameOf(uri)?.let { listOfNotNull(discoveries[it]) } ?: discoveries.values.toList()
        return models.firstNotNullOfOrNull { it.diagnostics[path] }?.map { it.message }.orEmpty()
    }
    
    /**
     * Forgets the results of the discoveries of [modules], or without [modules] of every module, so that their run
     * markers disappear.
     */
    fun clearTestItems(modules: Collection<Module>? = null) {
        forget(modules?.map { it.name } ?: discoveries.keys.toList())
    }
    
    /** Forgets the discovery of the module named [name], which was removed from the project, and its failure. */
    fun moduleRemoved(name: String) {
        failures.remove(name)?.notification?.expire()
        forget(listOf(name))
    }
    
    private fun forget(names: Collection<String>) {
        if (names.mapNotNull { discoveries.remove(it) }.isNotEmpty()) {
            DaemonCodeAnalyzer.getInstance(project).restart("RobotCode test items cleared")
        }
    }
    
    @TestOnly
    internal fun setTestItemsForTests(items: Array<RobotCodeTestItem>, module: Module? = null) {
        val key = keyOf(module) ?: return
        val current = discoveries[key]
        discoveries[key] = ModuleDiscovery(items, current?.supportsParseInclude ?: false, current?.diagnostics.orEmpty())
    }
    
    @TestOnly
    internal fun setDiagnosticsForTests(problems: Map<String, List<DiscoverDiagnostic>>, module: Module? = null) {
        val key = keyOf(module) ?: return
        val current = discoveries[key]
        discoveries[key] = ModuleDiscovery(
            current?.items ?: arrayOf(), current?.supportsParseInclude ?: false, problems.mapKeys { uriPath(it.key) }
        )
    }
    
    /** The discovered item of the file of [uri], or of the test or task at [line], from the model of its module. */
    fun findTestItem(
        uri: String,
        line: UInt? = null,
    ): RobotCodeTestItem? {
        // a module that has no model yet knows none of its files
        val items = moduleNameOf(uri)?.let { discoveries[it]?.items ?: arrayOf() } ?: testItems
        return findTestItem(items, uri, line)
    }
    
    fun findTestItem(
        root: RobotCodeTestItem,
        uri: String,
        line: UInt? = null,
    ): RobotCodeTestItem? {
        
        if (line == null) {
            if (root.isSameUri(uri)) {
                return root
            }
        } else {
            if (root.isSameUri(uri) && root.range != null && root.range.start.line == line) {
                return root
            }
        }
        
        return findTestItem(root.children ?: arrayOf(), uri, line)
    }
    
    fun findTestItem(
        testItems: Array<RobotCodeTestItem>, uri: String, line: UInt? = null
    ): RobotCodeTestItem? {
        testItems.forEach { item ->
            val found = findTestItem(item, uri, line)
            if (found != null) {
                return found
            }
        }
        
        return null
    }
    
    
    fun findTestItem(element: PsiElement): RobotCodeTestItem? {
        val directory = element as? PsiDirectory
        if (directory != null) {
            return findTestItem(directory.virtualFile.uri)
        }
        
        val containingFile = element.containingFile ?: return null
        if (containingFile !is RobotSuiteFile) {
            return null
        }
        
        if (element is RobotSuiteFile) {
            return findTestItem(containingFile.virtualFile.uri)
        }
        
        if (element.elementType !is IRobotFrameworkElementType) {
            return null
        }
        
        val psiDocumentManager = PsiDocumentManager.getInstance(project) ?: return null
        val document = psiDocumentManager.getDocument(containingFile) ?: return null
        val lineNumber = document.getLineNumber(element.startOffset)
        if (lineNumber <= 0) return null // this is a suite file and this is already caught above
        
        val columnNumber = element.startOffset - document.getLineStartOffset(lineNumber)
        if (columnNumber != 0) return null
        
        val result = findTestItem(containingFile.virtualFile.uri, lineNumber.toUInt())
        return result
    }

    /**
     * The discovered item that a context run of [element] runs: the suite of a folder or of a suite file, and for any
     * other element of a suite file the test or task whose body holds it, or else the suite of the file.
     */
    fun findContextTestItem(element: PsiElement): RobotCodeTestItem? {
        if (element is PsiDirectory || element is RobotSuiteFile) {
            return findTestItem(element)
        }
        val file = element.containingFile as? RobotSuiteFile ?: return null
        val suite = findTestItem(file.virtualFile?.uri ?: return null) ?: return null
        val document = PsiDocumentManager.getInstance(project).getDocument(file) ?: return null
        val tests = suite.children.orEmpty().filter { it.type == "test" || it.type == "task" }
        val caretLine = document.getLineNumber(element.textRange.startOffset)
        val line = enclosingTestLine(tests.mapNotNull { it.range?.start?.line?.toInt() }, caretLine) {
            document.charsSequence.subSequence(document.getLineStartOffset(it), document.getLineEndOffset(it))
        } ?: return suite
        return tests.firstOrNull { it.range?.start?.line?.toInt() == line } ?: suite
    }
}

/**
 * Removes the run markers of the modules whose interpreter is not usable, because none of their tests can run then. A
 * usable result starts their discoveries, which bring them back.
 */
class RobotCodeTestManagerEnvironmentListener(private val project: Project) : RobotCodeEnvironmentListener {
    override fun stateChanged(interpreter: PythonInterpreter, state: EnvironmentState) {
        val notUsable = state is EnvironmentState.Failed || (state is EnvironmentState.Checked && !state.isUsable)
        if (notUsable) {
            val environment = project.robotCodeEnvironment
            project.testManger.clearTestItems(
                ModuleManager.getInstance(project).modules.filter { environment.interpreterOf(it) == interpreter }
            )
        }
    }
}

private fun getRfcCompliantUri(virtualFile: VirtualFile): String {
    val filePath = virtualFile.path
    
    val normalizedPath = if (isWindows()) {
        filePath.replace("\\", "/")
    } else {
        filePath
    }
    
    return uncHostForm(Paths.get(normalizedPath).toUri().toString().removeSuffix("/"))
}

/**
 * Java writes the URI of a UNC path whose host is no valid host name, such as `\\wsl$\Ubuntu\…`, as `file:////wsl$/…`,
 * while the language server and LSP4IJ write `file://wsl$/…`; the URIs of discovery and of the open documents take
 * that form too.
 */
internal fun uncHostForm(uri: String): String {
    return if (uri.startsWith("file:////")) "file://" + uri.removePrefix("file:////") else uri
}

private fun isWindows(): Boolean = System.getProperty("os.name").lowercase().contains("win")

val VirtualFile.uri: String
    get() {
        return getRfcCompliantUri(this)
    }

val Project.testManger: RobotCodeTestManager
    get() {
        return this.service<RobotCodeTestManager>()
    }
