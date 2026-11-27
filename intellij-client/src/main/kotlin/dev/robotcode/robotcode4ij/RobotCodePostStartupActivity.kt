package dev.robotcode.robotcode4ij

import com.intellij.ide.lightEdit.LightEdit
import com.intellij.openapi.application.smartReadAction
import com.intellij.openapi.components.Service
import com.intellij.openapi.components.service
import com.intellij.openapi.extensions.PluginAware
import com.intellij.openapi.extensions.PluginDescriptor
import com.intellij.openapi.fileEditor.FileEditorManager
import com.intellij.openapi.fileEditor.FileEditorManagerEvent
import com.intellij.openapi.fileEditor.FileEditorManagerListener
import com.intellij.openapi.module.Module
import com.intellij.openapi.module.ModuleManager
import com.intellij.openapi.project.Project
import com.intellij.openapi.startup.ProjectActivity
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.openapi.vfs.VirtualFileManager
import com.intellij.psi.search.FileTypeIndex
import com.intellij.psi.search.FilenameIndex
import com.intellij.psi.search.GlobalSearchScope
import com.redhat.devtools.lsp4ij.ServerStatus
import dev.robotcode.robotcode4ij.editor.updateRobotCodeStatusBar
import dev.robotcode.robotcode4ij.listeners.RobotCodeVirtualFileListener
import dev.robotcode.robotcode4ij.lsp.langServerManager
import dev.robotcode.robotcode4ij.testing.testManger
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import java.util.concurrent.atomic.AtomicBoolean

class RobotCodePostStartupActivity : ProjectActivity, PluginAware {
    // the platform hands over the descriptor when it creates the activity
    override fun setPluginDescriptor(pluginDescriptor: PluginDescriptor) {
        RobotCodeUpdateAnnouncer.getInstance().pluginVersion = pluginDescriptor.version
    }

    override suspend fun execute(project: Project) {
        if (project.isDefault || LightEdit.owns(project)) {
            return
        }

        VirtualFileManager.getInstance().addAsyncFileListener(RobotCodeVirtualFileListener(project), project.testManger)

        val environment = project.robotCodeEnvironment
        environment.watchWorkspaceModel()

        // in any other project, RobotCode starts when the first Robot Framework file is opened
        if (smartReadAction(project) { containsRobotFrameworkFiles(project) }) {
            environment.markRobotProject()
        }
        // a Robot Framework file that was opened before this activity ran marked the project without a known version
        if (environment.isRobotProject) {
            project.announceNewVersion()
        }
    }
}

/**
 * Whether the project contains Robot Framework suite or resource files, or a `robot.toml` or `.robot.toml`.
 */
internal fun containsRobotFrameworkFiles(project: Project): Boolean {
    val scope = GlobalSearchScope.projectScope(project)
    return FileTypeIndex.containsFileOfType(RobotSuiteFileType, scope) ||
        FileTypeIndex.containsFileOfType(RobotResourceFileType, scope) ||
        listOf("robot.toml", ".robot.toml").any { FilenameIndex.getVirtualFilesByName(it, scope).isNotEmpty() }
}

/**
 * Whether [module] contains Robot Framework suite or resource files, or a `robot.toml` or `.robot.toml`, so that its
 * language server starts when the project is opened. It reads the indexes, so it runs in a read action in smart mode.
 */
internal fun containsRobotFrameworkFiles(module: Module): Boolean {
    val scope = module.moduleContentScope
    return FileTypeIndex.containsFileOfType(RobotSuiteFileType, scope) ||
        FileTypeIndex.containsFileOfType(RobotResourceFileType, scope) ||
        listOf("robot.toml", ".robot.toml").any { FilenameIndex.getVirtualFilesByName(it, scope).isNotEmpty() }
}

// The names of the modules that contained Robot Framework files when they were looked for last, null before. The
// platform cancels the scope when the project closes or the plugin is unloaded.
@Service(Service.Level.PROJECT)
private class RobotCodeModulesWithRobotFiles(private val project: Project, private val scope: CoroutineScope) {
    @Volatile
    var names: Set<String>? = null

    private val searching = AtomicBoolean(false)

    // looks for them once, unless they are known
    fun searchSoon() {
        if (names == null && searching.compareAndSet(false, true)) {
            scope.launch { project.detectRobotModules() }
        }
    }
}

/**
 * The modules that contain Robot Framework files, see [containsRobotFrameworkFiles], found in smart mode and kept for
 * [robotModules].
 */
internal suspend fun Project.detectRobotModules(): List<Module> {
    val modules = smartReadAction(this) {
        ModuleManager.getInstance(this).modules.filter { containsRobotFrameworkFiles(it) }
    }
    service<RobotCodeModulesWithRobotFiles>().names = modules.map { it.name }.toSet()
    return modules
}

/**
 * The modules that are Robot Framework projects, which have a profile selection, without reading the indexes: the only
 * module of a project with one, and otherwise the modules that [detectRobotModules] found and those whose language
 * server has started since. Before the first search, which this starts in the background, every module.
 */
internal fun Project.robotModules(): List<Module> {
    val modules = ModuleManager.getInstance(this).modules.toList()
    val search = service<RobotCodeModulesWithRobotFiles>()
    val found = search.names
    if (modules.size > 1 && found == null) {
        search.searchSoon()
    }
    if (modules.size <= 1 || found == null) {
        return modules
    }
    return modules.filter { it.name in found || langServerManager.statusOf(it) != ServerStatus.none }
}

/**
 * Marks the project as a Robot Framework project when a Robot Framework file is opened.
 */
class RobotCodeFileOpenedListener(private val project: Project) : FileEditorManagerListener {
    override fun fileOpened(source: FileEditorManager, file: VirtualFile) {
        if (file.fileType == RobotSuiteFileType || file.fileType == RobotResourceFileType) {
            project.robotCodeEnvironment.markRobotProject()
        }
    }

    // the status bar shows the server of the selected file's module
    override fun selectionChanged(event: FileEditorManagerEvent) {
        project.updateRobotCodeStatusBar()
    }
}
