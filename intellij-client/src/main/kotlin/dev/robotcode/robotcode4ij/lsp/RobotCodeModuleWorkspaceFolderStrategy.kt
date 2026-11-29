package dev.robotcode.robotcode4ij.lsp

import com.intellij.openapi.application.runReadActionBlocking
import com.intellij.openapi.module.Module
import com.intellij.openapi.module.ModuleManager
import com.intellij.openapi.module.ModuleUtilCore
import com.intellij.openapi.project.Project
import com.intellij.openapi.roots.ModuleRootManager
import com.intellij.openapi.roots.ProjectFileIndex
import com.intellij.openapi.vfs.VirtualFile
import com.redhat.devtools.lsp4ij.client.features.FileUriSupport
import com.redhat.devtools.lsp4ij.features.workspaceFolder.ProjectWorkspaceFolderStrategy
import org.eclipse.lsp4j.WorkspaceFolder
import java.net.URI
import java.nio.file.Paths

/**
 * One instance of the RobotCode language server per module: the root of an instance is the module's first content
 * root, named after the module, and the content roots of all modules are the workspace folders, so that each instance
 * gets those of its module.
 */
@Suppress("UnstableApiUsage")
class RobotCodeModuleWorkspaceFolderStrategy : ProjectWorkspaceFolderStrategy() {

    override fun hasServerInstances(): Boolean = true

    override fun getRoots(project: Project): List<VirtualFile> {
        return runReadActionBlocking {
            ModuleManager.getInstance(project).modules.flatMap {
                ModuleRootManager.getInstance(it).contentRoots.asList()
            }
        }
    }

    override fun getServerInstanceRoot(
        file: VirtualFile, project: Project, fileUriSupport: FileUriSupport
    ): WorkspaceFolder? {
        val module = servingModule(file, project) ?: return null
        return instanceRootOf(module, fileUriSupport)
    }

    companion object {
        /**
         * The module whose server serves [file]: the module of the file; for a file outside every module, the one
         * module whose SDK or libraries hold it, or else, as in VS Code, the only module of the project, and none in a
         * project with several.
         */
        fun servingModule(file: VirtualFile, project: Project): Module? {
            return runReadActionBlocking {
                ModuleUtilCore.findModuleForFile(file, project)
                    ?: ProjectFileIndex.getInstance(project).getOrderEntriesForFile(file)
                        .map { it.ownerModule }.distinct().singleOrNull()
                    ?: ModuleManager.getInstance(project).modules.singleOrNull()
            }
        }

        /**
         * The module of the instance with [root]: the module whose first content root the root is, also after the module
         * was renamed, as LSP4IJ keeps the root an instance was created with; else the module the root names, or null
         * when there is no such module any more, so that the instance runs as the server of the whole project.
         */
        fun moduleOfInstanceRoot(project: Project, root: WorkspaceFolder): Module? {
            val folder = try {
                Paths.get(URI(root.uri))
            } catch (_: Exception) {
                null
            }
            return runReadActionBlocking {
                val modules = ModuleManager.getInstance(project)
                modules.modules.firstOrNull { module ->
                    folder != null && ModuleRootManager.getInstance(module).contentRoots.firstOrNull()
                        ?.takeIf { it.isInLocalFileSystem }?.toNioPath() == folder
                } ?: modules.findModuleByName(root.name)
            }
        }

        /**
         * The module of the instance whose `initialize` request carries [folders]: they hold the root of the instance,
         * which is the module's first content root.
         */
        fun moduleOfWorkspaceFolders(project: Project, folders: List<WorkspaceFolder>?): Module? {
            val uris = folders.orEmpty().map { it.uri }.toSet()
            return runReadActionBlocking { ModuleManager.getInstance(project).modules.toList() }
                .firstOrNull { instanceRootOf(it)?.uri in uris }
        }

        /** The root of the instance of [module], or null when the module has no content root. */
        fun instanceRootOf(module: Module, fileUriSupport: FileUriSupport = FileUriSupport.DEFAULT): WorkspaceFolder? {
            val folder = runReadActionBlocking { ModuleRootManager.getInstance(module).contentRoots.firstOrNull() }
                ?: return null
            val uri = FileUriSupport.toString(folder, fileUriSupport) ?: return null
            return WorkspaceFolder(uri, module.name)
        }
    }
}
