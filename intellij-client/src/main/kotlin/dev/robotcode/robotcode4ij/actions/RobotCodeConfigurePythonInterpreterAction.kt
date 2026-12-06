package dev.robotcode.robotcode4ij.actions

import com.intellij.openapi.actionSystem.ActionUpdateThread
import com.intellij.openapi.actionSystem.AnAction
import com.intellij.openapi.actionSystem.AnActionEvent
import com.intellij.openapi.fileEditor.FileEditorManager
import com.intellij.openapi.module.Module
import com.intellij.openapi.options.Configurable
import com.intellij.openapi.options.SearchableConfigurable
import com.intellij.openapi.options.ShowSettingsUtil
import com.intellij.openapi.project.Project
import com.intellij.openapi.roots.ui.configuration.ProjectSettingsService
import dev.robotcode.robotcode4ij.lsp.RobotCodeModuleWorkspaceFolderStrategy
import java.util.function.Predicate

/**
 * Opens the settings where the Python interpreter of [module], or of the project, is chosen: PyCharm's Python
 * Interpreter page, found by its id, which does not change with the language of the IDE. Other IDEs with the Python
 * plugin, such as IntelliJ IDEA, have no such page; there the interpreter is the SDK of the module in Project
 * Structure.
 */
class RobotCodeConfigurePythonInterpreterAction : AnAction() {
    companion object {
        private const val PYTHON_INTERPRETER_PAGE = "com.jetbrains.python.configuration.PyActiveSdkModuleConfigurable"

        fun showPythonInterpreterSettings(project: Project, module: Module?) {
            if (Configurable.PROJECT_CONFIGURABLE.getExtensions(project).any { it.id == PYTHON_INTERPRETER_PAGE }) {
                val page = Predicate<Configurable> { it is SearchableConfigurable && it.id == PYTHON_INTERPRETER_PAGE }
                ShowSettingsUtil.getInstance().showSettingsDialog(project, page, null)
                return
            }
            val settings = ProjectSettingsService.getInstance(project)
            if (module != null) {
                // the Dependencies tab, which has the Module SDK
                settings.openModuleDependenciesSettings(module, null)
            } else {
                settings.openProjectSettings()
            }
        }
    }

    override fun getActionUpdateThread(): ActionUpdateThread = ActionUpdateThread.BGT

    override fun update(e: AnActionEvent) {
        e.presentation.isEnabled = e.project != null
    }

    // the module of the file in the selected editor, as the banner of that file has it
    override fun actionPerformed(e: AnActionEvent) {
        val project = e.project ?: return
        val module = FileEditorManager.getInstance(project).selectedFiles.firstOrNull()
            ?.let { RobotCodeModuleWorkspaceFolderStrategy.servingModule(it, project) }
        showPythonInterpreterSettings(project, module)
    }
}
