package dev.robotcode.robotcode4ij.lsp

import com.intellij.openapi.project.Project
import com.intellij.openapi.vfs.VirtualFile
import com.redhat.devtools.lsp4ij.client.features.LSPClientFeatures
import dev.robotcode.robotcode4ij.EnvironmentState
import dev.robotcode.robotcode4ij.robotCodeEnvironment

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
    val state = environment.state(interpreter)
    if (state == EnvironmentState.Unknown) {
        environment.requestCheck(interpreter)
    }
    return state.isUsable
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
}
