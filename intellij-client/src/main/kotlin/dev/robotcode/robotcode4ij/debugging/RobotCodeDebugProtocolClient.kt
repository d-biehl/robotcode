package dev.robotcode.robotcode4ij.debugging

import com.intellij.openapi.diagnostic.thisLogger
import com.jetbrains.rd.util.reactive.Signal
import kotlinx.coroutines.future.await
import org.eclipse.lsp4j.debug.ContinuedEventArguments
import org.eclipse.lsp4j.debug.ExitedEventArguments
import org.eclipse.lsp4j.debug.OutputEventArguments
import org.eclipse.lsp4j.debug.StoppedEventArguments
import org.eclipse.lsp4j.debug.TerminatedEventArguments
import org.eclipse.lsp4j.debug.services.IDebugProtocolClient
import org.eclipse.lsp4j.jsonrpc.services.JsonNotification
import java.util.concurrent.CompletableFuture

data class RobotEnqueuedArguments(var items: Array<String>) {
    override fun equals(other: Any?): Boolean {
        if (this === other) return true
        if (javaClass != other?.javaClass) return false
        
        other as RobotEnqueuedArguments
        
        return items.contentEquals(other.items)
    }
    
    override fun hashCode(): Int {
        return items.contentHashCode()
    }
}

data class RobotExitedEventArguments(
    var reportFile: String? = null,
    var logFile: String? = null,
    var outputFile: String? = null,
    var exitCode: Int? = null
)

data class RobotExecutionAttributes(
    var id: String? = null,
    var parentId: String? = null,
    var longname: String? = null,
    var template: String? = null,
    var status: String? = null,
    var message: String? = null,
    var elapsedtime: Int? = null,
    var source: String? = null,
    var lineno: Int? = null,
    var starttime: String? = null,
    var endtime: String? = null,
    var tags: Array<String>? = null,
    var metadata: Map<String, String>? = null,
    // the name and the library or resource of a keyword, and whether a failed keyword's failure was caught
    var kwname: String? = null,
    var libname: String? = null,
    var caught: Boolean? = null,
) {
    override fun equals(other: Any?): Boolean {
        if (this === other) return true
        if (javaClass != other?.javaClass) return false
        
        other as RobotExecutionAttributes
        
        if (elapsedtime != other.elapsedtime) return false
        if (lineno != other.lineno) return false
        if (id != other.id) return false
        if (parentId != other.parentId) return false
        if (longname != other.longname) return false
        if (template != other.template) return false
        if (status != other.status) return false
        if (message != other.message) return false
        if (source != other.source) return false
        if (starttime != other.starttime) return false
        if (endtime != other.endtime) return false
        if (tags != null) {
            if (other.tags == null) return false
            if (!tags.contentEquals(other.tags)) return false
        } else if (other.tags != null) return false
        if (metadata != other.metadata) return false
        if (kwname != other.kwname) return false
        if (libname != other.libname) return false
        if (caught != other.caught) return false

        return true
    }
    
    override fun hashCode(): Int {
        var result = elapsedtime?.hashCode() ?: 0
        result = 31 * result + (lineno ?: 0)
        result = 31 * result + (id?.hashCode() ?: 0)
        result = 31 * result + (parentId?.hashCode() ?: 0)
        result = 31 * result + (longname?.hashCode() ?: 0)
        result = 31 * result + (template?.hashCode() ?: 0)
        result = 31 * result + (status?.hashCode() ?: 0)
        result = 31 * result + (message?.hashCode() ?: 0)
        result = 31 * result + (source?.hashCode() ?: 0)
        result = 31 * result + (starttime?.hashCode() ?: 0)
        result = 31 * result + (endtime?.hashCode() ?: 0)
        result = 31 * result + (tags?.contentHashCode() ?: 0)
        result = 31 * result + (metadata?.hashCode() ?: 0)
        result = 31 * result + (kwname?.hashCode() ?: 0)
        result = 31 * result + (libname?.hashCode() ?: 0)
        result = 31 * result + (caught?.hashCode() ?: 0)
        return result
    }
}

// indices into failedKeywords: the failed keyword whose message and caught mark are the failure's, and the failed
// keywords from the innermost call out to the test
data class RobotFailure(var keyword: Int = 0, var calls: List<Int> = emptyList())

data class RobotExecutionEventArguments(
    var type: String,
    var id: String,
    var name: String,
    var parentId: String? = null,
    var attributes: RobotExecutionAttributes,
    var failedKeywords: Array<RobotExecutionAttributes>? = null,
    // in the order their keywords ended
    var failures: Array<RobotFailure>? = null,
) {
    override fun equals(other: Any?): Boolean {
        if (this === other) return true
        if (javaClass != other?.javaClass) return false

        other as RobotExecutionEventArguments

        if (type != other.type) return false
        if (id != other.id) return false
        if (attributes != other.attributes) return false
        if (failedKeywords != null) {
            if (other.failedKeywords == null) return false
            if (!failedKeywords.contentEquals(other.failedKeywords)) return false
        } else if (other.failedKeywords != null) return false
        if (failures != null) {
            if (other.failures == null) return false
            if (!failures.contentEquals(other.failures)) return false
        } else if (other.failures != null) return false

        return true
    }

    override fun hashCode(): Int {
        var result = type.hashCode()
        result = 31 * result + id.hashCode()
        result = 31 * result + attributes.hashCode()
        result = 31 * result + (failedKeywords?.contentHashCode() ?: 0)
        result = 31 * result + (failures?.contentHashCode() ?: 0)
        return result
    }
}

enum class RobotLogLevel {
    FAIL,
    ERROR,
    WARN,
    INFO,
    DEBUG,
    TRACE
}

data class RobotLogMessageEventArguments(
    var itemId: String? = null,
    var source: String? = null,
    var lineno: Int? = null,
    var column: Int? = null,
    var message: String? = null,
    var level: String? = null,
    var timestamp: String? = null,
    var html: String? = null
)

/**
 * The client side of the RobotCode debugger's protocol, which fires a signal per event. For a run whose debuggee sees
 * other paths than the IDE, [toIdePath] translates the paths that the Robot Framework events carry before the signals
 * fire; the ids stay as the debugger sent them.
 */
@Suppress("unused") class RobotCodeDebugProtocolClient(
    private val toIdePath: ((String) -> String)? = null
) : IDebugProtocolClient {
    var server: IRobotCodeDebugProtocolServer? = null
    
    var onStopped = Signal<StoppedEventArguments>()
    val onContinued = Signal<ContinuedEventArguments>()
    val onTerminated = Signal<TerminatedEventArguments?>()
    val onExited = Signal<ExitedEventArguments?>()
    
    val onRobotEnqueued = Signal<RobotEnqueuedArguments>()
    val onRobotStarted = Signal<RobotExecutionEventArguments>()
    val onRobotEnded = Signal<RobotExecutionEventArguments>()
    val onRobotSetFailed = Signal<RobotExecutionEventArguments>()
    val onRobotExited = Signal<RobotExitedEventArguments>()
    val onRobotLog = Signal<RobotLogMessageEventArguments>()
    val onRobotMessage = Signal<RobotLogMessageEventArguments>()
    val onOutput = Signal<OutputEventArguments>()

    // completed when the debugger accepts configuration requests; it exists before `initialize` is sent, because the
    // debugger sends the event before its response
    val initializedEvent = CompletableFuture<Unit>()

    override fun initialized() {
        super.initialized()
        initializedEvent.complete(Unit)
    }

    override fun exited(args: ExitedEventArguments?) {
        super.exited(args)
        onExited.fire(args)
    }
    
    override fun terminated(args: TerminatedEventArguments?) {
        super.terminated(args)
        onTerminated.fire(args)
    }
    
    override fun stopped(args: StoppedEventArguments) {
        super.stopped(args)
        onStopped.fire(args)
    }

    override fun continued(args: ContinuedEventArguments) {
        super.continued(args)
        onContinued.fire(args)
    }
    
    @JsonNotification("robotEnqueued")  fun robotEnqueued(args: RobotEnqueuedArguments) {
        thisLogger().trace("robotEnqueued")
        onRobotEnqueued.fire(args)
        server?.robotSync()
    }
    
    @JsonNotification("robotStarted") fun robotStarted(args: RobotExecutionEventArguments) {
        thisLogger().trace("robotStarted $args")
        onRobotStarted.fire(args.withIdePaths())
        server?.robotSync()
    }
    
    @JsonNotification("robotEnded") fun robotEnded(args: RobotExecutionEventArguments) {
        thisLogger().trace("robotEnded $args")
        onRobotEnded.fire(args.withIdePaths())
        server?.robotSync()
    }
    
    @JsonNotification("robotSetFailed") fun robotSetFailed(args: RobotExecutionEventArguments) {
        thisLogger().trace("robotSetFailed $args")
        onRobotSetFailed.fire(args.withIdePaths())
        server?.robotSync()
    }
    
    @JsonNotification("robotExited") fun robotExited(args: RobotExitedEventArguments) {
        thisLogger().trace("robotExited")
        onRobotExited.fire(args.withIdePaths())
        server?.robotSync()
    }
    
    @JsonNotification("robotLog") fun robotLog(args: RobotLogMessageEventArguments) {
        thisLogger().trace("robotLog")
        onRobotLog.fire(args.withIdePaths())
        server?.robotSync()
    }
    
    @JsonNotification("robotMessage") fun robotMessage(args: RobotLogMessageEventArguments) {
        thisLogger().trace("robotMessage")
        onRobotMessage.fire(args.withIdePaths())
        server?.robotSync()
    }
    
    override fun output(args: OutputEventArguments) {
        super.output(args)
        onOutput.fire(args)
    }

    private fun ideOf(path: String?): String? = path?.let { toIdePath?.invoke(it) ?: it }

    private fun RobotExecutionEventArguments.withIdePaths() = apply {
        attributes.source = ideOf(attributes.source)
        failedKeywords?.forEach { it.source = ideOf(it.source) }
    }

    private fun RobotLogMessageEventArguments.withIdePaths() = apply { source = ideOf(source) }

    private fun RobotExitedEventArguments.withIdePaths() = apply {
        outputFile = ideOf(outputFile)
        logFile = ideOf(logFile)
        reportFile = ideOf(reportFile)
    }
}
