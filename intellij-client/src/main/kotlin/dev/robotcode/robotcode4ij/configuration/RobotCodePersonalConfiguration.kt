package dev.robotcode.robotcode4ij.configuration

import com.intellij.openapi.components.BaseState
import com.intellij.openapi.components.Service
import com.intellij.openapi.components.SimplePersistentStateComponent
import com.intellij.openapi.components.State
import com.intellij.openapi.components.Storage
import com.intellij.openapi.components.StoragePathMacros
import com.intellij.openapi.components.service
import com.intellij.openapi.module.Module
import com.intellij.openapi.project.Project
import com.intellij.util.execution.ParametersListUtil
import dev.robotcode.robotcode4ij.configuration.SimplePersistentStateComponentHelper.delegate
import dev.robotcode.robotcode4ij.configuration.SimplePersistentStateComponentHelper.stringDelegate
import dev.robotcode.robotcode4ij.lsp.LanguageServerMode
import dev.robotcode.robotcode4ij.publishRobotCodeSettingsChanged

/**
 * The settings of the current user for a project, kept in the project's workspace file and not shared through version
 * control.
 */
@Service(Service.Level.PROJECT)
@State(name = "RobotCodePersonalSettings", storages = [Storage(StoragePathMacros.WORKSPACE_FILE)])
class RobotCodePersonalConfiguration(private val project: Project) :
    SimplePersistentStateComponent<RobotCodePersonalConfiguration.PersonalState>(PersonalState()) {
    companion object {
        fun getInstance(project: Project): RobotCodePersonalConfiguration = project.service()
    }

    // also called when the workspace file changes outside the IDE
    override fun loadState(state: PersonalState) {
        super.loadState(state)
        project.publishRobotCodeSettingsChanged()
    }

    /** The robot.toml profiles selected for the module named [module]. */
    class ModuleProfiles : BaseState() {
        var module by string()
        var profiles by list<String>()
    }

    // The arguments are stored as the command lines the user typed.
    class PersonalState : BaseState() {
        var extraArgs by string()
        var languageServerExtraArgs by string()

        // how the plugin connects to the language servers, as VS Code's robotcode.languageServer.mode
        var languageServerMode by enum(LanguageServerMode.AUTOMATIC)

        // the robot.toml profiles selected for the project by earlier versions, which a module without a selection of
        // its own uses; without any, the default-profiles of robot.toml apply
        var profiles by list<String>()

        // the robot.toml profiles selected for each module
        var moduleProfiles by list<ModuleProfiles>()

        // switches RobotCode off for the project, as VS Code's robotcode.disableExtension does
        var disableExtension by property(false)
    }

    var extraArgs by stringDelegate(PersonalState::extraArgs)
    var languageServerExtraArgs by stringDelegate(PersonalState::languageServerExtraArgs)
    var languageServerMode by delegate(PersonalState::languageServerMode)
    var profiles by delegate(PersonalState::profiles)
    var disableExtension by delegate(PersonalState::disableExtension)

    /**
     * The profiles selected for the module named [moduleName]: its own selection, or without one, and without a module,
     * the selection stored for the project.
     */
    fun profilesOf(moduleName: String?): List<String> {
        val own = state.moduleProfiles.firstOrNull { it.module == moduleName && moduleName != null }
        return (own?.profiles ?: state.profiles).toList()
    }

    fun profilesOf(module: Module?): List<String> = profilesOf(module?.name)

    /** Moves the selection of the module named [oldName] to the module's new name [newName], if it has one. */
    fun renameModule(oldName: String, newName: String) {
        val own = state.moduleProfiles.firstOrNull { it.module == oldName } ?: return
        setProfiles(newName, own.profiles.toList())
        state.moduleProfiles = state.moduleProfiles.filter { it.module != oldName }.toMutableList()
    }

    /** Stores [profiles] as the selection of the module named [moduleName]. */
    fun setProfiles(moduleName: String, profiles: List<String>) {
        val entry = ModuleProfiles().also {
            it.module = moduleName
            it.profiles = profiles.toMutableList()
        }
        state.moduleProfiles = (state.moduleProfiles.filter { it.module != moduleName } + entry).toMutableList()
    }

    val extraArgsList: List<String>
        get() = ParametersListUtil.parse(extraArgs)

    val languageServerExtraArgsList: List<String>
        get() = ParametersListUtil.parse(languageServerExtraArgs)
}
