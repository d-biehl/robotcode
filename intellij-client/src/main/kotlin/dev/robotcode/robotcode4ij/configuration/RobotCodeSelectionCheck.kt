package dev.robotcode.robotcode4ij.configuration

import com.intellij.notification.Notification
import com.intellij.notification.NotificationAction
import com.intellij.notification.NotificationGroupManager
import com.intellij.notification.NotificationType
import com.intellij.openapi.application.ApplicationManager
import com.intellij.openapi.components.Service
import com.intellij.openapi.components.service
import com.intellij.openapi.module.Module
import com.intellij.openapi.module.ModuleManager
import com.intellij.openapi.project.Project
import com.intellij.openapi.util.text.StringUtil
import dev.robotcode.robotcode4ij.RobotCodeBundle
import dev.robotcode.robotcode4ij.firstModule
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import org.jetbrains.annotations.VisibleForTesting
import java.util.concurrent.ConcurrentHashMap

/**
 * The names of the selection of [module] that select no profile of its `robot.toml`, as `robotcode profiles list`
 * reports them; none when the list cannot be read. The list also names the names of other `-p` options, such as those
 * of the extra arguments, which are no part of the selection.
 */
internal suspend fun Project.unknownSelectedProfiles(module: Module): List<String> {
    val selection = RobotCodePersonalConfiguration.getInstance(this).profilesOf(module)
    if (selection.isEmpty()) {
        return emptyList()
    }
    val unknown = (readProfileListInBackground(module, selection) as? ProfileListResult.Read)?.list?.unknownSelected
    return unknown.orEmpty().filter { it in selection }
}

/**
 * Reports the names of a module's selection that select no profile, with the actions that fix the selection, one
 * notification per module. The platform cancels the scope when the project closes or the plugin is unloaded.
 */
@Service(Service.Level.PROJECT)
internal class RobotCodeSelectionCheck(private val project: Project, private val scope: CoroutineScope) {

    // what is reported for one module: its notification and the names it names
    private class Report(val notification: Notification, val names: List<String>)

    // by the name of the module
    private val reports = ConcurrentHashMap<String, Report>()

    private val checks = ConcurrentHashMap<String, Job>()

    /** The notification about the selection of [module], or without [module] of the project's first module. */
    @VisibleForTesting
    internal fun notificationOf(module: Module? = null): Notification? {
        return (module ?: project.firstModule)?.let { reports[it.name]?.notification }
    }

    internal val notification: Notification?
        @VisibleForTesting get() = notificationOf()

    /**
     * Reads the profile list of [module] with its selection in the background and reports what it names, after a start
     * of the module's server. A check of an earlier start that is still running is cancelled.
     */
    fun check(module: Module) {
        val job = scope.launch(start = CoroutineStart.LAZY) { report(module, project.unknownSelectedProfiles(module)) }
        checks.put(module.name, job)?.cancel()
        job.start()
    }

    /**
     * Shows one notification for those of [names] that the selection of [module] still contains, on the EDT: the same
     * names again show nothing new, other ones replace it, and none expire it, so a selection that is valid again
     * leaves none.
     */
    fun report(module: Module, names: List<String>) {
        val application = ApplicationManager.getApplication()
        if (!application.isDispatchThread) {
            application.invokeLater({ report(module, names) }, project.disposed)
            return
        }
        // a result about an older selection names nothing that the selection still contains
        val selection = RobotCodePersonalConfiguration.getInstance(project).profilesOf(module)
        val current = names.filter { it in selection }
        val last = reports[module.name]
        if (current.isEmpty()) {
            reports.remove(module.name)?.notification?.expire()
            return
        }
        if (last != null && current == last.names && !last.notification.isExpired) {
            return
        }
        last?.notification?.expire()
        val quoted = current.joinToString(", ") { "\"${StringUtil.escapeXmlEntities(it)}\"" }
        val text = if (ModuleManager.getInstance(project).modules.size > 1) {
            RobotCodeBundle.message("profiles.unknown.textOfModule", quoted, current.size, module.name)
        } else {
            RobotCodeBundle.message("profiles.unknown.text", quoted, current.size)
        }
        val notification = NotificationGroupManager.getInstance().getNotificationGroup(NOTIFICATION_GROUP)
            .createNotification(
                RobotCodeBundle.message("profiles.unknown.title", current.size), text, NotificationType.ERROR
            )
        notification.addAction(NotificationAction.createSimpleExpiring(RobotCodeBundle.message("profiles.unknown.remove")) {
            val profiles = RobotCodePersonalConfiguration.getInstance(project).profilesOf(module)
            project.storeProfileSelection(module, profiles.filter { it !in current })
        })
        notification.addAction(NotificationAction.createSimpleExpiring(RobotCodeBundle.message("profiles.unknown.select")) {
            project.selectConfigurationProfiles(module)
        })
        reports[module.name] = Report(notification, current)
        notification.notify(project)
    }

    private companion object {
        private const val NOTIFICATION_GROUP = "RobotCode"
    }
}

/** The check of the profile selections of the project's modules. */
internal val Project.selectionCheck: RobotCodeSelectionCheck
    get() = service<RobotCodeSelectionCheck>()
