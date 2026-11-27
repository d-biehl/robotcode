package dev.robotcode.robotcode4ij.lsp

import com.intellij.openapi.project.Project
import com.redhat.devtools.lsp4ij.LanguageServerEnablementSupport
import com.redhat.devtools.lsp4ij.LanguageServerFactory
import com.redhat.devtools.lsp4ij.client.LanguageClientImpl
import com.redhat.devtools.lsp4ij.client.features.LSPClientFeatures
import com.redhat.devtools.lsp4ij.client.features.LSPWorkspaceFolderFeature
import com.redhat.devtools.lsp4ij.features.workspaceFolder.WorkspaceFolderStrategy
import com.redhat.devtools.lsp4ij.server.StreamConnectionProvider
import dev.robotcode.robotcode4ij.isRobotCodeDisabled
import dev.robotcode.robotcode4ij.languageServerEnabled
import dev.robotcode.robotcode4ij.lsp.RobotCodeModuleWorkspaceFolderStrategy.Companion.moduleOfInstanceRoot
import dev.robotcode.robotcode4ij.lsp.features.RobotDiagnosticsFeature
import dev.robotcode.robotcode4ij.lsp.features.RobotHoverFeature
import dev.robotcode.robotcode4ij.lsp.features.RobotSemanticTokensFeature
import org.eclipse.lsp4j.WorkspaceFolder
import org.eclipse.lsp4j.services.LanguageServer

@Suppress("UnstableApiUsage") class RobotCodeLanguageServerFactory : LanguageServerFactory,
                                                                     LanguageServerEnablementSupport {
    override fun createConnectionProvider(project: Project): StreamConnectionProvider {
        return RobotCodeLanguageServer(project)
    }
    
    override fun createConnectionProvider(project: Project, instanceRoot: WorkspaceFolder): StreamConnectionProvider {
        return RobotCodeLanguageServer(project, moduleOfInstanceRoot(project, instanceRoot))
    }
    
    override fun createClientFeatures(): LSPClientFeatures {
        return RobotCodeClientFeatures()
            .setDiagnosticFeature(RobotDiagnosticsFeature())
            .setSemanticTokensFeature(RobotSemanticTokensFeature())
            .setHoverFeature(RobotHoverFeature())
            .setWorkspaceFolderFeature(object : LSPWorkspaceFolderFeature() {
                override fun createStrategy(): WorkspaceFolderStrategy = RobotCodeModuleWorkspaceFolderStrategy()
            })
    }
    
    override fun createLanguageClient(project: Project): LanguageClientImpl {
        return RobotCodeLanguageClient(project)
    }
    
    override fun createLanguageClient(project: Project, instanceRoot: WorkspaceFolder): LanguageClientImpl {
        return RobotCodeLanguageClient(project, moduleOfInstanceRoot(project, instanceRoot))
    }
    
    override fun getServerInterface(): Class<out LanguageServer?> {
        return RobotCodeServerApi::class.java
    }
    
    // the interpreter decides per module, in the client features of the module's server
    override fun isEnabled(project: Project): Boolean {
        val manager = project.langServerManager
        return !manager.isStartBlocked && !manager.isDisabledForSession && !project.isRobotCodeDisabled
    }
    
    // LSP4IJ disables the server from the Language Servers tool window and after repeated failed starts
    override fun setEnabled(enabled: Boolean, project: Project) {
        if (enabled) {
            project.languageServerEnabled()
        } else {
            project.langServerManager.disableForSession()
        }
    }
}

