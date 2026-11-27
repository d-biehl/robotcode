package dev.robotcode.robotcode4ij.debugging

import com.intellij.testFramework.fixtures.BasePlatformTestCase
import com.redhat.devtools.lsp4ij.ServerStatus
import dev.robotcode.robotcode4ij.lsp.InstanceOperations
import dev.robotcode.robotcode4ij.lsp.langServerManager
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import org.eclipse.lsp4j.WorkspaceFolder
import org.eclipse.lsp4j.debug.StackFrame
import java.util.Collections
import java.util.concurrent.TimeUnit

/** The language server that the variable hover of the debugger asks: the one of the file's module. */
class RobotCodeHoverServerTest : BasePlatformTestCase() {

    private val calls: MutableList<String> = Collections.synchronizedList(mutableListOf())
    private lateinit var original: InstanceOperations

    override fun setUp() {
        super.setUp()
        original = project.langServerManager.operations
        project.langServerManager.operations = object : InstanceOperations {
            override fun start(root: WorkspaceFolder) {
                calls.add("start ${root.name}")
            }

            override fun stop(root: WorkspaceFolder) {
                calls.add("stop ${root.name}")
            }

            override fun stopAll() {
                calls.add("stop all")
            }

            override fun status(root: WorkspaceFolder): ServerStatus = ServerStatus.none
        }
    }

    override fun tearDown() {
        try {
            project.langServerManager.operations = original
        } finally {
            super.tearDown()
        }
    }

    fun testAStoppedServerOfTheFilesModuleGivesNoExpressionAndStartsNothing() {
        val file = myFixture.configureByText("suite.robot", "*** Test Cases ***\nFirst\n    Log    \${user}\n")
        val debugServer = FakeDebugServer()
        val scope = CoroutineScope(Dispatchers.Default)
        val frame = RobotCodeStackFrame(StackFrame().apply { id = 1 }, debugServer, scope, 0, true)
        val evaluator = RobotCodeDebuggerEvaluator(debugServer, frame, scope)

        val info = evaluator.getExpressionInfoAtOffsetAsync(project, myFixture.editor.document, 36, false)
            .blockingGet(10, TimeUnit.SECONDS)

        assertNull(info)
        assertEmpty(calls)
        assertEquals(ServerStatus.none, project.langServerManager.statusOf(module))
        assertNotNull(file)
    }
}
