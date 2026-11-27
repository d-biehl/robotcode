package dev.robotcode.robotcode4ij

import com.google.gson.JsonObject
import com.intellij.execution.CantRunException
import com.intellij.execution.configurations.GeneralCommandLine
import com.intellij.openapi.module.Module
import com.intellij.openapi.project.Project
import dev.robotcode.robotcode4ij.configuration.RobotCodeServerSettingsMapper
import dev.robotcode.robotcode4ij.lsp.languageServerCommandLine
import dev.robotcode.robotcode4ij.testing.fullDiscoveryCommandLine

/**
 * What a running language server got at its start. The port is left out, because every start gets another one.
 */
internal data class ServerSnapshot(
    val commandLine: List<String>,
    val environment: Map<String, String>,
    val workDirectory: String?,
    val settings: String,
    val initializationOptions: String
) {
    constructor(commandLine: GeneralCommandLine, settings: JsonObject, initializationOptions: JsonObject) : this(
        commandLine.getCommandLineList(null), commandLine.environment.toMap(), commandLine.workDirectory?.path,
        settings.toString(), initializationOptions.toString()
    )
}

/**
 * What the last full discovery ran with.
 */
internal data class DiscoverySnapshot(
    val commandLine: List<String>,
    val environment: Map<String, String>,
    val workDirectory: String?
) {
    constructor(commandLine: GeneralCommandLine) : this(
        commandLine.getCommandLineList(null), commandLine.environment.toMap(), commandLine.workDirectory?.path
    )
}

/** Whether a change needs a restart of the language server, a full discovery, or both. */
internal data class RestartWork(val server: Boolean, val discovery: Boolean)

/** Whether a running server that got [old] would get something else now, [new]; without either, nothing changed. */
internal fun serverChanged(old: ServerSnapshot?, new: ServerSnapshot?): Boolean {
    return old != null && new != null && old != new
}

/**
 * Compares what the running server and the last discovery got with what they would get now. Without a server or a
 * discovery that ran before, there is nothing to compare, and nothing is needed.
 */
internal fun decideRestart(
    oldServer: ServerSnapshot?,
    newServer: ServerSnapshot?,
    oldDiscovery: DiscoverySnapshot?,
    newDiscovery: DiscoverySnapshot?
): RestartWork {
    return RestartWork(
        server = serverChanged(oldServer, newServer),
        discovery = oldDiscovery != null && newDiscovery != null && oldDiscovery != newDiscovery
    )
}

private const val PORT_PLACEHOLDER = "<port>"

/**
 * What the language server of [module], or without [module] the server of the whole project, would get now, or null
 * when its command line cannot be built.
 */
internal fun Project.serverSnapshot(module: Module? = null): ServerSnapshot? {
    return try {
        ServerSnapshot(
            languageServerCommandLine(PORT_PLACEHOLDER, module),
            RobotCodeServerSettingsMapper.toJsonTree(this, module),
            RobotCodeServerSettingsMapper.toInitializationOptions(this, module)
        )
    } catch (_: CantRunException) {
        null
    }
}

/**
 * What a full discovery of [module], or without [module] of the project's first module, would run with now, or null
 * when its command line cannot be built.
 */
internal fun Project.discoverySnapshot(module: Module? = null): DiscoverySnapshot? {
    return try {
        DiscoverySnapshot(fullDiscoveryCommandLine(module))
    } catch (_: CantRunException) {
        null
    }
}
