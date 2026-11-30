package dev.robotcode.robotcode4ij.debugging

import com.jetbrains.rd.util.lifetime.Lifetime
import com.jetbrains.rd.util.reactive.Signal
import dev.robotcode.robotcode4ij.WslPathMapper
import org.eclipse.lsp4j.debug.ContinuedEventArguments
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test

class RobotCodeDebugProtocolClientTest {

    @Test
    fun aContinuedEventIsPassedOnToTheSignal() {
        val client = RobotCodeDebugProtocolClient()
        val received = mutableListOf<ContinuedEventArguments>()
        client.onContinued.advise(Lifetime.Eternal) { received.add(it) }

        val event = ContinuedEventArguments().apply { threadId = 0; allThreadsContinued = true }
        client.continued(event)

        assertEquals(listOf(event), received)
    }

    // a client of a run inside the distribution "Ubuntu", whose debuggee sees the drive C: below `/mnt/c`
    private val mapper = WslPathMapper("Ubuntu", "\\\\wsl.localhost\\", "/mnt/", listOf('C'))
    private val wslClient = RobotCodeDebugProtocolClient { mapper.toIde(it) ?: it }

    private fun <T : Any> received(signal: Signal<T>): MutableList<T> {
        return mutableListOf<T>().also { list -> signal.advise(Lifetime.Eternal) { list.add(it) } }
    }

    private fun execution(source: String?) = RobotExecutionEventArguments(
        type = "test", id = "/mnt/c/p/a.robot;Suite.First;5", name = "First", parentId = "/mnt/c/p/a.robot;Suite",
        attributes = RobotExecutionAttributes(id = "/mnt/c/p/a.robot;Suite.First;5", source = source, lineno = 5),
        failedKeywords = arrayOf(RobotExecutionAttributes(source = "/mnt/c/p/keywords.resource", lineno = 3))
    )

    @Test
    fun theSourceOfAStartedTestBecomesTheIdesPathAndItsIdsStay() {
        val started = received(wslClient.onRobotStarted)

        wslClient.robotStarted(execution("/mnt/c/p/a.robot"))

        assertEquals("C:\\p\\a.robot", started.single().attributes.source)
        assertEquals("/mnt/c/p/a.robot;Suite.First;5", started.single().id)
        assertEquals("/mnt/c/p/a.robot;Suite", started.single().parentId)
        assertEquals("/mnt/c/p/a.robot;Suite.First;5", started.single().attributes.id)
    }

    @Test
    fun theSourcesOfTheFailedKeywordsOfAnEndedTestBecomeTheIdesPaths() {
        val ended = received(wslClient.onRobotEnded)
        val failed = received(wslClient.onRobotSetFailed)

        wslClient.robotEnded(execution("/mnt/c/p/a.robot"))
        wslClient.robotSetFailed(execution("/mnt/c/p/a.robot"))

        assertEquals("C:\\p\\a.robot", ended.single().attributes.source)
        assertEquals("C:\\p\\keywords.resource", ended.single().failedKeywords!!.single().source)
        assertEquals("C:\\p\\a.robot", failed.single().attributes.source)
        assertEquals("C:\\p\\keywords.resource", failed.single().failedKeywords!!.single().source)
    }

    @Test
    fun theSourceOfALogMessageBecomesTheIdesPath() {
        val logs = received(wslClient.onRobotLog)
        val messages = received(wslClient.onRobotMessage)

        wslClient.robotLog(
            RobotLogMessageEventArguments(itemId = "/mnt/c/p/a.robot;Suite", source = "/mnt/c/p/a.robot")
        )
        wslClient.robotMessage(RobotLogMessageEventArguments(source = "/mnt/c/p/b.robot"))

        assertEquals("C:\\p\\a.robot", logs.single().source)
        assertEquals("/mnt/c/p/a.robot;Suite", logs.single().itemId)
        assertEquals("C:\\p\\b.robot", messages.single().source)
    }

    @Test
    fun theOutputFilesOfTheRunBecomeTheIdesPaths() {
        val exited = received(wslClient.onRobotExited)

        wslClient.robotExited(
            RobotExitedEventArguments("/mnt/c/p/report.html", "/mnt/c/p/log.html", "/mnt/c/p/output.xml", 1)
        )

        assertEquals(
            RobotExitedEventArguments("C:\\p\\report.html", "C:\\p\\log.html", "C:\\p\\output.xml", 1), exited.single()
        )
    }

    @Test
    fun theIdsOfEnqueuedItemsStay() {
        val enqueued = received(wslClient.onRobotEnqueued)

        wslClient.robotEnqueued(RobotEnqueuedArguments(arrayOf("/mnt/c/p/a.robot;Suite.First;5")))

        assertArrayEquals(arrayOf("/mnt/c/p/a.robot;Suite.First;5"), enqueued.single().items)
    }

    @Test
    fun aLocalRunKeepsThePaths() {
        val client = RobotCodeDebugProtocolClient()
        val started = received(client.onRobotStarted)

        client.robotStarted(execution("/home/u/p/a.robot"))

        assertEquals("/home/u/p/a.robot", started.single().attributes.source)
    }
}
