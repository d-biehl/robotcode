package dev.robotcode.robotcode4ij.lsp

import dev.robotcode.robotcode4ij.InterpreterKind

/** How the plugin connects to a language server, after VS Code's `robotcode.languageServer.mode`. */
enum class LanguageServerMode {
    AUTOMATIC,

    /** The protocol goes over the server process's standard input and output. */
    STDIO,

    /** The server connects to a port that the plugin listens on. */
    SOCKET,

    /** The server listens on a port, and the plugin connects to it. */
    TCP
}

/**
 * The connection to the server of a module whose interpreter has [kind]: "Automatic" is a socket for a local
 * interpreter, as before, and TCP for a WSL interpreter, whose loopback is not the IDE's.
 */
internal fun connectionModeOf(setting: LanguageServerMode, kind: InterpreterKind): LanguageServerMode {
    return when {
        setting != LanguageServerMode.AUTOMATIC -> setting
        kind == InterpreterKind.WSL -> LanguageServerMode.TCP
        else -> LanguageServerMode.SOCKET
    }
}
