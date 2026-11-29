package dev.robotcode.robotcode4ij.lsp

import com.intellij.openapi.project.Project
import com.intellij.openapi.vfs.VirtualFile
import com.redhat.devtools.lsp4ij.client.features.LSPClientFeatures
import dev.robotcode.robotcode4ij.EnvironmentState
import dev.robotcode.robotcode4ij.InterpreterKind
import dev.robotcode.robotcode4ij.robotCodeEnvironment
import org.eclipse.lsp4j.InitializeParams
import org.eclipse.lsp4j.WorkspaceFolder

/**
 * Whether the language server of the module that serves [file], see
 * [RobotCodeModuleWorkspaceFolderStrategy.servingModule], may serve the file: not after a failed start of that server,
 * and only while the module's interpreter is usable. It never waits for the check of the interpreter: without a
 * result, it requests one and the file is not served yet, and a usable result starts the server.
 */
internal fun Project.isServedByItsModule(file: VirtualFile): Boolean {
    val module = RobotCodeModuleWorkspaceFolderStrategy.servingModule(file, this) ?: return true
    if (langServerManager.isStartBlocked(module)) {
        return false
    }
    val environment = robotCodeEnvironment
    val interpreter = environment.interpreterOf(module)
    val state = environment.stateOf(module)
    if (state == EnvironmentState.Unknown) {
        environment.requestCheck(interpreter)
    }
    return state.isUsable
}

/**
 * The process id that the `initialize` request of the instance with the workspace [folders] carries: none for the
 * server of a module with a WSL interpreter, where the IDE's process id means nothing, and otherwise [processId].
 */
internal fun Project.processIdForInstance(folders: List<WorkspaceFolder>?, processId: Int?): Int? {
    val module = RobotCodeModuleWorkspaceFolderStrategy.moduleOfWorkspaceFolders(this, folders) ?: return processId
    return if (robotCodeEnvironment.interpreterOf(module).kind == InterpreterKind.WSL) null else processId
}

/**
 * The client features of a RobotCode language server. A file is decided by the interpreter of its module before
 * LSP4IJ's own check, so that the instance of a module whose interpreter is not usable is not kept.
 */
@Suppress("UnstableApiUsage")
class RobotCodeClientFeatures : LSPClientFeatures() {
    override fun isEnabled(file: VirtualFile): Boolean {
        return project.isServedByItsModule(file) && super.isEnabled(file)
    }

    override fun initializeParams(initializeParams: InitializeParams) {
        super.initializeParams(initializeParams)
        initializeParams.processId =
            project.processIdForInstance(initializeParams.workspaceFolders, initializeParams.processId)
    }
}
