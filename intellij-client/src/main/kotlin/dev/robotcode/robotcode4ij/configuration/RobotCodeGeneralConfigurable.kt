package dev.robotcode.robotcode4ij.configuration

import com.intellij.openapi.module.Module
import com.intellij.openapi.module.ModuleManager
import com.intellij.openapi.options.BoundSearchableConfigurable
import com.intellij.openapi.project.Project
import com.intellij.openapi.ui.DialogPanel
import com.intellij.ui.dsl.builder.bindSelected
import com.intellij.ui.dsl.builder.panel
import dev.robotcode.robotcode4ij.RobotCodeBundle
import dev.robotcode.robotcode4ij.editor.updateRobotCodeStatusBar
import dev.robotcode.robotcode4ij.publishRobotCodeSettingsChanged
import dev.robotcode.robotcode4ij.robotModules
import dev.robotcode.robotcode4ij.robotCodeSwitchChanged
import javax.swing.JLabel

/**
 * The "General" page below the "Robot Framework" node. Its values are personal, so new projects do not get it; "Show
 * whats new on update" applies to all projects.
 */
class RobotCodeGeneralConfigurable(private val project: Project) : BoundSearchableConfigurable(
    RobotCodeBundle.message("settings.general.displayName"),
    helpTopic = "",
    "dev.robotcode.robotcode4ij.projectsettings.general"
) {

    private val personalSettings = RobotCodePersonalConfiguration.getInstance(project)
    private val applicationSettings = RobotCodeApplicationConfiguration.getInstance()

    // the modules with a profile selection, the only one in a project with one module; the settings for new projects
    // have none
    private val profileModules: List<Module> = if (project.isDefault) emptyList() else project.robotModules()

    // the profile selection of each module as the page shows it, by the module's name, which Apply stores
    private val profiles = LinkedHashMap<String, List<String>>()

    private fun storedProfiles(): Map<String, List<String>> {
        return profileModules.associate { it.name to personalSettings.profilesOf(it) }
    }

    // RobotCode has no topic in the IDE help, so the settings dialog falls back to the parent's topic
    override fun getHelpTopic(): String? = null

    override fun createPanel(): DialogPanel {
        val labels = HashMap<String, JLabel>()
        fun showProfiles() {
            labels.forEach { (name, label) ->
                label.text = profiles[name].orEmpty().joinToString(", ")
                    .ifEmpty { RobotCodeBundle.message("settings.general.profiles.default") }
            }
        }
        profiles.putAll(storedProfiles())

        return panel {
            row {
                checkBox(RobotCodeBundle.message("settings.general.disableExtension"))
                    .bindSelected(personalSettings::disableExtension)
            }.rowComment(RobotCodeBundle.message("settings.general.disableExtension.comment"))
            row(RobotCodeBundle.message("settings.general.extraArgs")) {
                commandLineField(personalSettings::extraArgs)
            }.rowComment(RobotCodeBundle.message("settings.general.extraArgs.comment"))
            // one row for each module, named after it in a project with several
            profileModules.forEachIndexed { index, module ->
                val title = if (ModuleManager.getInstance(project).modules.size > 1) {
                    RobotCodeBundle.message("settings.general.profilesOfModule", module.name)
                } else {
                    RobotCodeBundle.message("settings.general.profiles")
                }
                val row = row(title) {
                    labels[module.name] = label("").component
                    button(RobotCodeBundle.message("settings.general.profiles.select")) {
                        val selection = profiles[module.name].orEmpty()
                        project.chooseProfiles(module, selection) { profiles[module.name] = it }
                            ?.let { profiles[module.name] = it }
                        showProfiles()
                    }
                }
                if (index == profileModules.lastIndex) {
                    row.rowComment(RobotCodeBundle.message("settings.general.profiles.comment"))
                }
            }
            showProfiles()
            row {
                checkBox(RobotCodeBundle.message("settings.general.showWhatsNewOnUpdate"))
                    .bindSelected(applicationSettings::showWhatsNewOnUpdate)
            }.rowComment(RobotCodeBundle.message("settings.general.showWhatsNewOnUpdate.comment"))

            onIsModified { profiles != storedProfiles() }
            onReset {
                profiles.clear()
                profiles.putAll(storedProfiles())
                showProfiles()
            }
            onApply {
                val stored = storedProfiles()
                profiles.filter { (name, selection) -> stored[name] != selection }
                    .forEach { (name, selection) -> personalSettings.setProfiles(name, selection) }
            }
        }
    }

    override fun apply() {
        val disabled = personalSettings.disableExtension
        val profilesBefore = storedProfiles()
        super.apply()
        if (storedProfiles() != profilesBefore) {
            project.updateRobotCodeStatusBar()
        }
        // switched on again, RobotCode starts with the other values of the page, and switched off, nothing restarts
        if (personalSettings.disableExtension != disabled) {
            project.robotCodeSwitchChanged()
        }
        // the restart manager decides whether the change needs a restart or a discovery, and of which modules
        if (personalSettings.disableExtension == disabled) {
            project.publishRobotCodeSettingsChanged()
        }
    }
}
