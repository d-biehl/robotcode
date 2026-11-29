package dev.robotcode.robotcode4ij.lsp

import com.intellij.execution.CantRunException
import com.intellij.execution.configurations.GeneralCommandLine
import com.intellij.openapi.application.ApplicationManager
import com.intellij.openapi.diagnostic.thisLogger
import com.intellij.openapi.module.Module
import com.intellij.openapi.project.Project
import com.intellij.openapi.vfs.VirtualFile
import com.redhat.devtools.lsp4ij.server.CannotStartProcessException
import com.redhat.devtools.lsp4ij.server.LanguageServerLogErrorHandler
import com.redhat.devtools.lsp4ij.server.OSProcessStreamConnectionProvider
import dev.robotcode.robotcode4ij.InterpreterKind
import dev.robotcode.robotcode4ij.RobotCodeBundle
import dev.robotcode.robotcode4ij.buildRobotCodeCommandLine
import dev.robotcode.robotcode4ij.firstModule
import dev.robotcode.robotcode4ij.robotCodeEnvironment
import dev.robotcode.robotcode4ij.configuration.RobotCodePersonalConfiguration
import dev.robotcode.robotcode4ij.configuration.RobotCodeServerSettingsMapper
import dev.robotcode.robotcode4ij.recordServerSnapshot
import java.io.InputStream
import java.io.OutputStream
import java.net.ServerSocket
import java.net.Socket
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/** How the plugin connects to the language server of [module], or without [module] of the project's first module. */
internal fun Project.languageServerModeOf(module: Module? = null): LanguageServerMode {
    val target = module ?: firstModule
    val kind = target?.let { robotCodeEnvironment.interpreterOf(it).kind } ?: InterpreterKind.NONE
    return connectionModeOf(RobotCodePersonalConfiguration.getInstance(this).languageServerMode, kind)
}

/** The arguments of `language-server` for [mode], with [port] for a socket or TCP connection. */
internal fun languageServerArguments(mode: LanguageServerMode, port: String): Array<String> {
    return when (mode) {
        LanguageServerMode.STDIO -> arrayOf("language-server", "--stdio")
        LanguageServerMode.TCP -> arrayOf("language-server", "--tcp", port, "--single-client")
        else -> arrayOf("language-server", "--socket", port)
    }
}

/**
 * The command line of the language server of [module], or without [module] of the project's one, in the module's
 * connection mode, with [port] for a socket or TCP connection.
 */
internal fun Project.languageServerCommandLine(port: String, module: Module? = null): GeneralCommandLine {
    return buildRobotCodeCommandLine(
        languageServerArguments(languageServerModeOf(module), port),
        extraArgs = RobotCodePersonalConfiguration.getInstance(this).languageServerExtraArgsList.toTypedArray(),
        module = module
    )
}

/**
 * Starts the language server of [module], or without [module] the project's one, and connects to it in the [mode] of
 * the module: through a socket that the server connects to, through TCP to the server's own port, or over the
 * process's standard input and output. [commandLineFor] builds the command line for the port.
 */
class RobotCodeLanguageServer(
    private val project: Project,
    private val module: Module? = null,
    private val mode: () -> LanguageServerMode = { project.languageServerModeOf(module) },
    private val commandLineFor: (port: Int) -> GeneralCommandLine = { port ->
        project.languageServerCommandLine("$port", module)
    }
) : OSProcessStreamConnectionProvider() {

    private val logHandlers = CopyOnWriteArrayList<LanguageServerLogErrorHandler>()
    private val connected = AtomicBoolean(false)
    private val stopped = AtomicBoolean(false)

    private var inputStream: InputStream? = null
    private var outputStream: OutputStream? = null
    private var stdio = false
    private var listener: ServerSocket? = null
    private var clientSocket: Socket? = null

    override fun getInitializationOptions(rootUri: VirtualFile?): Any {
        return RobotCodeServerSettingsMapper.toInitializationOptions(project, module)
    }

    // LSP4IJ writes the server's stderr into the server's log through the handlers it registers here; stdout goes to
    // them as well
    override fun addLogErrorHandler(handler: LanguageServerLogErrorHandler) {
        logHandlers.add(handler)
        super.addLogErrorHandler(handler)
    }

    // A process that ends before it connects fails start() with its exit code. And stop() lets the process end by
    // itself before the base stop() marks the provider as stopped. LSP4IJ would take both for an unexpected stop.
    override fun addUnexpectedServerStopHandler(handler: Runnable) {
        super.addUnexpectedServerStopHandler {
            if (connected.get() && !stopped.get()) {
                handler.run()
            }
        }
    }

    // A process that the IDE's WSL agent started has no process id on the Windows side, and its pid() throws. LSP4IJ
    // reads the id after start() only to show it, and would fail the start.
    override fun getPid(): Long? {
        return try {
            super.getPid()
        } catch (_: UnsupportedOperationException) {
            null
        }
    }

    override fun start() {
        try {
            when (mode()) {
                LanguageServerMode.STDIO -> startOnStdio()
                LanguageServerMode.TCP -> startAndConnectTcp()
                else -> startAndConnect()
            }
        } catch (e: Exception) {
            // Without it, LSP4IJ would start the server again for every editor that needs it. A stop during the start,
            // for a restart or because the project closes, is no failed start.
            if (!stopped.get()) {
                project.langServerManager.reportStartFailure(module)
            }
            throw if (e is CantRunException) CannotStartProcessException(e.message) else e
        }
    }

    private fun startAndConnect() {
        val listener = createLanguageServerListener()
        this.listener = listener
        try {
            commandLine = commandLineFor(listener.localPort)
            thisLogger().info("Start robotcode language server with command $commandLine")
            // what this server gets, for deciding later whether a settings change needs a restart
            project.recordServerSnapshot(module)
            super.start()
        } catch (e: Exception) {
            // no server will connect
            listener.close()
            throw e
        }

        forwardStdout()

        val process = processHandler.process
        val socket = acceptLanguageServer(
            listener,
            exitCode = { if (process.isAlive) null else process.exitValue() },
            endProcess = { process.destroy() }
        )
        useSocket(socket)
    }

    // The server listens on a port that is free on the IDE's loopback; inside WSL, WSL's localhost forwarding carries
    // the connection to it.
    private fun startAndConnectTcp() {
        val port = freeLanguageServerPort()
        commandLine = commandLineFor(port)
        thisLogger().info("Start robotcode language server with command $commandLine")
        project.recordServerSnapshot(module)
        super.start()
        forwardStdout()

        val kind = (module ?: project.firstModule)?.let { project.robotCodeEnvironment.interpreterOf(it).kind }
        // inside WSL, the start fails when WSL's localhost forwarding is off, where stdio still works
        val timeoutKey =
            if (kind == InterpreterKind.WSL) "languageServer.start.timeout.wsl" else "languageServer.start.timeout.tcp"
        val process = processHandler.process
        val socket = connectToLanguageServer(
            port,
            exitCode = { if (process.isAlive) null else process.exitValue() },
            endProcess = { process.destroy() },
            timeoutMessage = { seconds -> RobotCodeBundle.message(timeoutKey, seconds) }
        )
        useSocket(socket)
    }

    // stdout carries the protocol, so LSP4IJ's own streams are the connection
    private fun startOnStdio() {
        stdio = true
        commandLine = commandLineFor(0)
        thisLogger().info("Start robotcode language server with command $commandLine")
        project.recordServerSnapshot(module)
        super.start()
        connected.set(true)
    }

    // LSP4IJ copies stdout into a pipe that nothing reads, because the protocol goes through a socket; a server that
    // prints a lot would block once the pipe is full
    private fun forwardStdout() {
        val stdout = super.getInputStream()
        ApplicationManager.getApplication().executeOnPooledThread {
            forwardLines(stdout) { line -> logHandlers.forEach { it.logError(line) } }
        }
    }

    private fun useSocket(socket: Socket) {
        clientSocket = socket
        inputStream = socket.getInputStream()
        outputStream = socket.getOutputStream()
        connected.set(true)
    }

    override fun stop() {
        if (!stopped.compareAndSet(false, true)) {
            return
        }

        // On a stop or restart, LSP4IJ sends the exit notification and calls stop() on a pooled thread, and the server
        // ends by itself. When the project closes, LSP4IJ calls stop() on the EDT without the exit notification.
        if (!ApplicationManager.getApplication().isDispatchThread) {
            processHandler?.process?.waitFor(2, TimeUnit.SECONDS)
        }

        inputStream = null
        outputStream = null
        clientSocket?.close()
        clientSocket = null
        listener?.close()
        listener = null
        super.stop()
    }

    override fun getInputStream(): InputStream {
        return if (stdio) super.getInputStream() else inputStream!!
    }

    override fun getOutputStream(): OutputStream {
        return if (stdio) super.getOutputStream() else outputStream!!
    }
}
