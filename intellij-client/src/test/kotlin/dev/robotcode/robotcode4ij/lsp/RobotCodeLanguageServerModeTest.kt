package dev.robotcode.robotcode4ij.lsp

import dev.robotcode.robotcode4ij.InterpreterKind
import com.redhat.devtools.lsp4ij.server.CannotStartProcessException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.net.ConnectException
import java.net.Socket
import kotlin.time.Duration.Companion.milliseconds

class RobotCodeLanguageServerModeTest {

    @Test
    fun automaticIsASocketForALocalInterpreterAndTcpForAWslInterpreter() {
        assertEquals(LanguageServerMode.SOCKET, connectionModeOf(LanguageServerMode.AUTOMATIC, InterpreterKind.LOCAL))
        assertEquals(LanguageServerMode.TCP, connectionModeOf(LanguageServerMode.AUTOMATIC, InterpreterKind.WSL))
    }

    @Test
    fun aChosenModeAppliesToEveryKind() {
        for (mode in listOf(LanguageServerMode.STDIO, LanguageServerMode.SOCKET, LanguageServerMode.TCP)) {
            for (kind in InterpreterKind.entries) {
                assertEquals("$mode for $kind", mode, connectionModeOf(mode, kind))
            }
        }
    }

    @Test
    fun theCommandLineFollowsTheMode() {
        assertEquals(listOf("language-server", "--socket", "4711"), languageServerArguments(LanguageServerMode.SOCKET, "4711").toList())
        assertEquals(
            listOf("language-server", "--tcp", "4711", "--single-client"),
            languageServerArguments(LanguageServerMode.TCP, "4711").toList()
        )
        assertEquals(listOf("language-server", "--stdio"), languageServerArguments(LanguageServerMode.STDIO, "4711").toList())
    }

    @Test
    fun theConnectionIsTriedAgainUntilTheServerListens() {
        var tries = 0
        val socket = Socket()

        val connected = connectToLanguageServer(
            4711, exitCode = { null }, endProcess = {}, timeoutMessage = { it }, pollInterval = 1.milliseconds,
            connect = { if (++tries < 3) throw ConnectException("refused") else socket }
        )

        assertSame(socket, connected)
        assertEquals(3, tries)
    }

    @Test
    fun aServerThatEndsBeforeTheConnectionFailsTheStartWithItsExitCode() {
        val error = assertThrows(CannotStartProcessException::class.java) {
            connectToLanguageServer(
                4711, exitCode = { 3 }, endProcess = {}, timeoutMessage = { it }, pollInterval = 1.milliseconds,
                connect = { throw ConnectException("refused") }
            )
        }

        assertTrue(error.message!!.contains("3"))
    }

    @Test
    fun aServerThatCannotBeReachedIsEndedAndFailsTheStartWithTheMessage() {
        var ended = false

        val error = assertThrows(CannotStartProcessException::class.java) {
            connectToLanguageServer(
                4711, exitCode = { null }, endProcess = { ended = true }, timeoutMessage = { "not within $it s" },
                timeout = 20.milliseconds, pollInterval = 1.milliseconds, connect = { throw ConnectException("refused") }
            )
        }

        assertEquals("not within 0 s", error.message)
        assertTrue(ended)
    }
}
