package dev.robotcode.robotcode4ij.configuration

import com.intellij.execution.CantRunException
import com.intellij.execution.ExecutionException
import com.intellij.execution.configurations.GeneralCommandLine
import com.intellij.execution.process.CapturingProcessAdapter
import com.intellij.execution.process.OSProcessHandler
import com.intellij.execution.process.ProcessOutput
import com.intellij.openapi.fileEditor.FileEditorManager
import com.intellij.openapi.module.Module
import com.intellij.openapi.project.Project
import com.intellij.openapi.ui.popup.JBPopupFactory
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.platform.ide.progress.runWithModalProgressBlocking
import com.intellij.ui.dsl.listCellRenderer.textListCellRenderer
import dev.robotcode.robotcode4ij.EnvironmentResult
import dev.robotcode.robotcode4ij.RobotCodeBundle
import dev.robotcode.robotcode4ij.buildRobotCodeCommandLine
import dev.robotcode.robotcode4ij.defaultPathArguments
import dev.robotcode.robotcode4ij.editor.updateRobotCodeStatusBar
import dev.robotcode.robotcode4ij.firstModule
import dev.robotcode.robotcode4ij.lsp.RobotCodeModuleWorkspaceFolderStrategy
import dev.robotcode.robotcode4ij.publishRobotCodeSettingsChanged
import dev.robotcode.robotcode4ij.robotCodeEnvironment
import dev.robotcode.robotcode4ij.robotModules
import dev.robotcode.robotcode4ij.robotSettings
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** A profile as `robotcode profiles list` reports it. */
@Serializable
internal data class ProfileInfo(val name: String, val description: String = "", val selected: Boolean = false)

/**
 * The output of `robotcode --format json profiles list`. The messages explain an empty list; [unknownSelected] names the
 * names and patterns of the selection that select no profile.
 */
@Serializable
internal data class ProfileList(
    val profiles: List<ProfileInfo> = emptyList(),
    val messages: List<String> = emptyList(),
    val unknownSelected: List<String> = emptyList()
)

private val profileListJson = Json { ignoreUnknownKeys = true }

/**
 * What the profile list shows for a selection, as VS Code's picker does. [selection] is the selection without the
 * [removed] names, which `robot.toml` no longer defines.
 */
internal data class ProfileChoice(
    val profiles: List<ProfileInfo>,
    val messages: List<String>,
    val removed: List<String>,
    val selection: List<String>
) {
    /** The profiles that `robotcode` reports as selected, which are those of `default-profiles` without a selection. */
    val checked: List<String>
        get() = profiles.filter { it.selected }.map { it.name }

    /** The selection that confirming stores, in the order of the list; no name means that `default-profiles` apply. */
    fun confirm(checkedNames: Collection<String>): List<String> {
        return profiles.map { it.name }.filter { it in checkedNames }
    }
}

/**
 * The choice for [selection] and the [list] that `robotcode` read for it. Only the names that the list reports as
 * selecting no profile leave the selection: patterns and hidden profiles that select a profile stay, and a list that
 * could not be read removes nothing.
 */
internal fun profileChoice(selection: List<String>, list: ProfileList): ProfileChoice {
    val removed = selection.filter { it in list.unknownSelected }
    return ProfileChoice(list.profiles, list.messages, removed, selection.filter { it !in removed })
}

/** The profile list, or the text that says why it could not be read. */
internal sealed class ProfileListResult {
    data class Read(val list: ProfileList) : ProfileListResult()
    data class Error(val message: String) : ProfileListResult()
}

private const val ERROR_LINES = 5

/** The profile list in the [output] of `robotcode profiles list`, or the beginning of its error output. */
internal fun profileListResult(output: ProcessOutput): ProfileListResult {
    if (output.exitCode != 0) {
        val lines = output.stderr.lines().filter { it.isNotBlank() }.take(ERROR_LINES)
        val details = lines.joinToString("\n")
            .ifEmpty { RobotCodeBundle.message("profiles.error.exitCode", output.exitCode.toString()) }
        return ProfileListResult.Error(RobotCodeBundle.message("profiles.error", details))
    }
    return try {
        ProfileListResult.Read(profileListJson.decodeFromString<ProfileList>(output.stdout))
    } catch (_: IllegalArgumentException) {
        ProfileListResult.Error(
            RobotCodeBundle.message("profiles.error", RobotCodeBundle.message("profiles.error.output"))
        )
    }
}

/**
 * Reads the profile list of [module], or without [module] of the project's first module, for [selection] with a
 * progress that can be cancelled, once the module's interpreter is usable. Returns null when the user cancels the
 * progress.
 */
internal fun Project.readProfileList(module: Module?, selection: List<String>): ProfileListResult? {
    return try {
        val target = module ?: firstModule ?: throw CantRunException(EnvironmentResult.NoInterpreter.message)
        val environment = robotCodeEnvironment
        environment.ensureUsableForRun(environment.interpreterOf(target), environment.ownerOf(target))
        val commandLine = profileListCommandLine(target, selection)
        runWithModalProgressBlocking(this, RobotCodeBundle.message("profiles.progress")) {
            profileListResult(runCancellable(commandLine))
        }
    } catch (e: CantRunException) {
        ProfileListResult.Error(e.message ?: "")
    } catch (_: ExecutionException) {
        ProfileListResult.Error(
            RobotCodeBundle.message("profiles.error", RobotCodeBundle.message("profiles.error.notStarted"))
        )
    } catch (_: CancellationException) {
        null
    }
}

/**
 * Reads the profile list of [module], or without [module] of the project's first module, for [selection] without a
 * progress, once the running check of its interpreter has finished. Returns null when that interpreter is not usable
 * or `robotcode` cannot be started.
 */
internal suspend fun Project.readProfileListInBackground(module: Module?, selection: List<String>): ProfileListResult? {
    val target = module ?: firstModule ?: return null
    val environment = robotCodeEnvironment
    environment.awaitRunningCheck(environment.interpreterOf(target))
    if (!environment.stateOf(target).isUsable) {
        return null
    }
    return try {
        profileListResult(runCancellable(profileListCommandLine(target, selection)))
    } catch (_: ExecutionException) {
        null
    }
}

// `profiles list` of [module] with the default paths of the "Robot" page
private fun Project.profileListCommandLine(module: Module, selection: List<String>): GeneralCommandLine {
    return buildRobotCodeCommandLine(
        (defaultPathArguments(robotSettings.robotPaths) + listOf("profiles", "list")).toTypedArray(),
        profiles = selection.toTypedArray(), format = "json", module = module
    )
}

private const val POLL_MILLIS = 100L

// ends the process when the progress is cancelled
private suspend fun runCancellable(commandLine: GeneralCommandLine): ProcessOutput = withContext(Dispatchers.IO) {
    val output = ProcessOutput()
    val handler = OSProcessHandler(commandLine)
    handler.addProcessListener(CapturingProcessAdapter(output))
    handler.startNotify()
    try {
        while (!handler.waitFor(POLL_MILLIS)) {
            ensureActive()
        }
    } finally {
        if (!handler.isProcessTerminated) {
            handler.destroyProcess()
        }
    }
    output
}

/**
 * Opens the profile list of [module] for [selection]. As soon as the list is read, [cleaned] gets the selection without
 * the profiles that `robot.toml` no longer defines, also when the user then cancels the list. Returns the confirmed
 * selection, or null when the user cancels or the list could not be read.
 */
internal fun Project.chooseProfiles(
    module: Module?, selection: List<String>, cleaned: (List<String>) -> Unit
): List<String>? {
    val result = readProfileList(module, selection) ?: return null
    val choice = (result as? ProfileListResult.Read)?.let { profileChoice(selection, it.list) }
    if (choice != null && choice.removed.isNotEmpty()) {
        cleaned(choice.selection)
    }
    val dialog = RobotCodeProfilesDialog(this, choice, (result as? ProfileListResult.Error)?.message)
    if (!dialog.showAndGet() || choice == null || choice.profiles.isEmpty()) {
        return null
    }
    return choice.confirm(dialog.checkedNames)
}

/**
 * Stores [profiles] as the selection of [module], which restarts the module's language server and discovery: the
 * restart manager finds their command lines changed.
 */
internal fun Project.storeProfileSelection(module: Module, profiles: List<String>) {
    val settings = RobotCodePersonalConfiguration.getInstance(this)
    if (profiles != settings.profilesOf(module)) {
        settings.setProfiles(module.name, profiles)
        publishRobotCodeSettingsChanged()
        updateRobotCodeStatusBar()
    }
}

/**
 * The modules with a profile selection that Select Configuration Profiles... offers, the module of [selected], the file
 * in the selected editor, at the top.
 */
internal fun Project.profileModuleChoice(selected: VirtualFile?): List<Module> {
    val module = selected?.let { RobotCodeModuleWorkspaceFolderStrategy.servingModule(it, this) }
    return robotModules().sortedBy { if (it == module) 0 else 1 }
}

/**
 * Opens the profile list for the selection of [module] and stores the selection at once, as VS Code's command does.
 * Without [module], it asks for one of the modules with a profile selection when there are several, with the module
 * of the file in the selected editor at the top, as VS Code asks for the workspace folder.
 */
internal fun Project.selectConfigurationProfiles(module: Module? = null) {
    if (module != null) {
        val selection = RobotCodePersonalConfiguration.getInstance(this).profilesOf(module)
        chooseProfiles(module, selection) { storeProfileSelection(module, it) }
            ?.let { storeProfileSelection(module, it) }
        return
    }
    val modules = profileModuleChoice(FileEditorManager.getInstance(this).selectedFiles.firstOrNull())
    if (modules.size <= 1) {
        (modules.singleOrNull() ?: firstModule)?.let { selectConfigurationProfiles(it) }
        return
    }
    JBPopupFactory.getInstance().createPopupChooserBuilder(modules)
        .setTitle(RobotCodeBundle.message("profiles.module.chooser"))
        .setRenderer(textListCellRenderer<Module?> { it?.name })
        .setItemChosenCallback { selectConfigurationProfiles(it) }
        .createPopup()
        .showCenteredInCurrentWindow(this)
}
