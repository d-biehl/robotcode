package dev.robotcode.robotcode4ij.editor

import com.intellij.openapi.fileEditor.FileEditor
import com.intellij.openapi.project.DumbAware
import com.intellij.openapi.project.Project
import com.intellij.openapi.util.text.StringUtil
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.ui.EditorNotificationPanel
import com.intellij.ui.EditorNotificationProvider
import com.intellij.ui.EditorNotifications
import dev.robotcode.robotcode4ij.EnvironmentState
import dev.robotcode.robotcode4ij.InterpreterOwner
import dev.robotcode.robotcode4ij.RobotCodeBundle
import dev.robotcode.robotcode4ij.RobotResourceFileType
import dev.robotcode.robotcode4ij.RobotSuiteFileType
import dev.robotcode.robotcode4ij.actions.RobotCodeConfigurePythonInterpreterAction
import dev.robotcode.robotcode4ij.isRobotCodeDisabled
import dev.robotcode.robotcode4ij.lsp.RobotCodeModuleWorkspaceFolderStrategy
import dev.robotcode.robotcode4ij.lsp.langServerManager
import dev.robotcode.robotcode4ij.restartAll
import dev.robotcode.robotcode4ij.robotCodeEnvironment
import dev.robotcode.robotcode4ij.setRobotCodeDisabled
import org.jetbrains.annotations.TestOnly
import java.util.concurrent.ConcurrentHashMap
import java.util.function.Function
import javax.swing.JComponent

/**
 * The text of the banner for an interpreter that RobotCode cannot use: the result of the check. It names what is
 * missing, not how to install it; which tool and which version a project uses for that is the project's decision.
 */
internal fun bannerText(state: EnvironmentState, owner: InterpreterOwner = InterpreterOwner.Project): String {
    return "<html>" + StringUtil.escapeXmlEntities(state.messageFor(owner)) + "</html>"
}

@Suppress("DialogTitleCapitalization")
class EditorNotificationProvider : EditorNotificationProvider, DumbAware {
    companion object {
        // the projects whose banner the user closed, until the IDE restarts
        private val dismissed = ConcurrentHashMap.newKeySet<String>()

        @TestOnly
        internal fun clearDismissedForTests() {
            dismissed.clear()
        }
    }

    override fun collectNotificationData(
        project: Project,
        file: VirtualFile
    ): Function<in FileEditor, out JComponent?>? {
        val robotFile = file.fileType == RobotSuiteFileType || file.fileType == RobotResourceFileType
        if (!robotFile || project.isRobotCodeDisabled) {
            return null
        }

        // never waits for the check; the banner is updated when the result arrives. It names the interpreter of the
        // module whose server serves the file; a file that no server serves gets none.
        val environment = project.robotCodeEnvironment
        val module = RobotCodeModuleWorkspaceFolderStrategy.servingModule(file, project) ?: return null
        val interpreter = environment.interpreterOf(module)
        val state = environment.stateOf(module)
        if (project.locationHash in dismissed) {
            return null
        }
        if (state == EnvironmentState.Unknown) {
            environment.requestCheck(interpreter)
        }
        if ((state !is EnvironmentState.Checked && state !is EnvironmentState.Failed) || state.isUsable) {
            return null
        }

        return Function { editor ->
            val panel = EditorNotificationPanel(editor, EditorNotificationPanel.Status.Warning)
            panel.text = bannerText(state, environment.ownerOf(module))
            panel.createActionLabel(RobotCodeBundle.message("python.banner.configure")) {
                RobotCodeConfigurePythonInterpreterAction.showPythonInterpreterSettings(project, module)
            }
            panel.createActionLabel(RobotCodeBundle.message("python.banner.retry")) {
                project.langServerManager.retry(module)
            }
            panel.createActionLabel(RobotCodeBundle.message("python.banner.disable")) {
                project.setRobotCodeDisabled(true)
            }
            panel.setCloseAction {
                dismissed.add(project.locationHash)
                EditorNotifications.getInstance(project).updateAllNotifications()
            }
            panel
        }
    }
}
