package dev.robotcode.robotcode4ij.configuration

import com.intellij.openapi.options.BoundSearchableConfigurable
import com.intellij.openapi.project.Project
import com.intellij.openapi.ui.DialogPanel
import com.intellij.ui.dsl.builder.bindItem
import com.intellij.ui.dsl.builder.panel
import com.intellij.ui.dsl.listCellRenderer.textListCellRenderer
import dev.robotcode.robotcode4ij.RobotCodeBundle
import dev.robotcode.robotcode4ij.lsp.LanguageServerMode
import dev.robotcode.robotcode4ij.publishRobotCodeSettingsChanged

// VS Code's values, apart from "Automatic", which VS Code does not have
private fun modeLabel(mode: LanguageServerMode): String = when (mode) {
    LanguageServerMode.AUTOMATIC -> RobotCodeBundle.message("settings.languageServer.mode.automatic")
    LanguageServerMode.STDIO -> "stdio"
    LanguageServerMode.SOCKET -> "socket"
    LanguageServerMode.TCP -> "tcp"
}

/**
 * The "Language Server" page below the "Robot Framework" node. Its values are personal, so new projects do not get it.
 */
class RobotCodeLanguageServerConfigurable(private val project: Project) : BoundSearchableConfigurable(
    RobotCodeBundle.message("settings.languageServer.displayName"),
    helpTopic = "",
    "dev.robotcode.robotcode4ij.projectsettings.languageserver"
) {

    private val personalSettings = RobotCodePersonalConfiguration.getInstance(project)

    // RobotCode has no topic in the IDE help, so the settings dialog falls back to the parent's topic
    override fun getHelpTopic(): String? = null

    override fun createPanel(): DialogPanel {
        return panel {
            row(RobotCodeBundle.message("settings.languageServer.mode")) {
                comboBox(LanguageServerMode.entries, textListCellRenderer<LanguageServerMode?> { it?.let(::modeLabel) })
                    .bindItem(
                        { personalSettings.languageServerMode },
                        { personalSettings.languageServerMode = it ?: LanguageServerMode.AUTOMATIC }
                    )
            }.rowComment(RobotCodeBundle.message("settings.languageServer.mode.comment"))
            row(RobotCodeBundle.message("settings.languageServer.extraArgs")) {
                commandLineField(personalSettings::languageServerExtraArgs)
            }.rowComment(RobotCodeBundle.message("settings.languageServer.extraArgs.comment"))
        }
    }

    override fun apply() {
        super.apply()
        // the restart manager decides whether the change needs a restart
        project.publishRobotCodeSettingsChanged()
    }
}
