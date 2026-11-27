package dev.robotcode.robotcode4ij.lsp

import com.intellij.openapi.components.Service
import com.intellij.openapi.components.service
import com.intellij.openapi.diagnostic.thisLogger
import com.intellij.openapi.module.Module
import com.intellij.openapi.project.Project
import dev.robotcode.robotcode4ij.editor.updateRobotCodeStatusBar
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.future.await
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import org.eclipse.lsp4j.services.LanguageServer
import java.util.concurrent.ConcurrentHashMap
import kotlin.time.Duration.Companion.seconds

/**
 * Keeps the versions that the running language servers report, per module, for the status bar. Nothing waits for them.
 */
@Service(Service.Level.PROJECT)
class RobotCodeProjectInfoService(private val project: Project, private val scope: CoroutineScope) {
    companion object {
        private val TIMEOUT = 30.seconds
    }

    // by the name of the server's module, and "" for a server of the whole project
    private val infos = ConcurrentHashMap<String, ProjectInfo>()
    private val jobs = ConcurrentHashMap<String, Job>()

    /** The versions that the server of [module], or without [module] the server of the whole project, reported. */
    fun infoOf(module: Module?): ProjectInfo? = infos[module?.name.orEmpty()]

    /** Asks [server], the server of [module] that has just started, for its versions. */
    fun serverStarted(module: Module?, server: LanguageServer?) {
        val key = module?.name.orEmpty()
        jobs.remove(key)?.cancel()
        jobs[key] = scope.launch {
            val received = try {
                withTimeoutOrNull(TIMEOUT) {
                    (server as? RobotCodeServerApi)?.projectInfo()?.await()
                }
            } catch (e: Exception) {
                // ends a cancelled coroutine; a failed request is only logged
                currentCoroutineContext().ensureActive()
                thisLogger().warn("The language server did not report the project information", e)
                null
            }
            if (received != null) infos[key] = received else infos.remove(key)
            project.updateRobotCodeStatusBar()
        }
    }

    fun serverStopped(module: Module?) {
        val key = module?.name.orEmpty()
        jobs.remove(key)?.cancel()
        infos.remove(key)
        project.updateRobotCodeStatusBar()
    }
}

val Project.robotCodeProjectInfo: RobotCodeProjectInfoService
    get() = this.service<RobotCodeProjectInfoService>()
