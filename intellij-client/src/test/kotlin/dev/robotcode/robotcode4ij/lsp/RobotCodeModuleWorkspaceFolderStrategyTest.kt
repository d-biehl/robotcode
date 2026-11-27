package dev.robotcode.robotcode4ij.lsp

import com.intellij.openapi.module.Module
import com.intellij.openapi.roots.ModuleRootModificationUtil
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.openapi.vfs.VirtualFile
import com.intellij.testFramework.HeavyPlatformTestCase
import com.intellij.testFramework.PsiTestUtil
import com.redhat.devtools.lsp4ij.client.features.FileUriSupport
import org.eclipse.lsp4j.WorkspaceFolder
import java.io.File

/** Which instance serves a file, with real modules, which the light test fixture with its single module cannot have. */
class RobotCodeModuleWorkspaceFolderStrategyTest : HeavyPlatformTestCase() {

    private val strategy = RobotCodeModuleWorkspaceFolderStrategy()
    private lateinit var base: File

    override fun setUp() {
        super.setUp()
        base = createTempDirectory()
    }

    private fun file(path: String): VirtualFile {
        val file = File(base, path).apply {
            parentFile.mkdirs()
            if (path.endsWith("/")) mkdirs() else writeText("*** Test Cases ***\n")
        }
        return LocalFileSystem.getInstance().refreshAndFindFileByIoFile(file)!!
    }

    private fun moduleWithRoots(name: String, vararg roots: String): Module {
        return createModule(name).also { module -> roots.forEach { PsiTestUtil.addContentRoot(module, file("$it/")) } }
    }

    private fun rootOf(file: VirtualFile): WorkspaceFolder? {
        return strategy.getServerInstanceRoot(file, project, FileUriSupport.DEFAULT)
    }

    private fun rootNamed(name: String, folder: String): WorkspaceFolder {
        return WorkspaceFolder(FileUriSupport.toString(file("$folder/"), FileUriSupport.DEFAULT), name)
    }

    fun testAModuleHasInstances() {
        assertTrue(strategy.hasServerInstances())
    }

    fun testEachModuleGetsItsFirstContentRootNamedAfterIt() {
        moduleWithRoots("a", "a")
        moduleWithRoots("b", "b", "b2")

        assertEquals(rootNamed("a", "a"), rootOf(file("a/tests/a.robot")))
        assertEquals(rootNamed("b", "b"), rootOf(file("b/tests/b.robot")))
        assertEquals(rootNamed("b", "b"), rootOf(file("b2/more.robot")))
    }

    fun testAContentRootGivesItsOwnModule() {
        moduleWithRoots("a", "a")
        moduleWithRoots("b", "b", "b2")

        assertEquals(rootNamed("a", "a"), rootOf(file("a/")))
        assertEquals(rootNamed("b", "b"), rootOf(file("b2/")))
    }

    fun testANestedModuleGetsItsOwnRoot() {
        moduleWithRoots("a", "a")
        moduleWithRoots("inner", "a/inner")

        assertEquals(rootNamed("inner", "a/inner"), rootOf(file("a/inner/x.robot")))
        assertEquals(rootNamed("inner", "a/inner"), rootOf(file("a/inner/")))
        assertEquals(rootNamed("a", "a"), rootOf(file("a/y.robot")))
    }

    // LSP4IJ keeps the root an instance was created with, also after the module was renamed
    fun testAnInstanceRootGivesTheModuleOfItsFolderAlsoAfterARename() {
        moduleWithRoots("a", "a")
        val b = moduleWithRoots("b", "b")

        assertEquals(b, RobotCodeModuleWorkspaceFolderStrategy.moduleOfInstanceRoot(project, rootNamed("old name", "b")))
    }

    fun testTheWorkspaceFoldersAreTheContentRootsOfAllModules() {
        moduleWithRoots("a", "a")
        moduleWithRoots("b", "b", "b2")

        val folders = strategy.getWorkspaceFolders(project, FileUriSupport.DEFAULT).map { it.uri }

        listOf("a", "b", "b2").forEach { assertContainsElements(folders, rootNamed("x", it).uri) }
    }

    // a module with the folder [name] as content root, and the folders [libraries] as its library roots, as the
    // libraries of an interpreter
    private fun moduleWithLibraries(name: String, vararg libraries: String): Module {
        return moduleWithRoots(name, name).also { module ->
            libraries.forEach { ModuleRootModificationUtil.addModuleLibrary(module, file("$it/").url) }
        }
    }

    fun testAFileOutsideEveryModuleGoesToTheModuleWhoseLibrariesHoldIt() {
        moduleWithLibraries("a", "libA")
        moduleWithLibraries("b", "libShared")
        moduleWithLibraries("c", "libShared")

        assertEquals(rootNamed("a", "a"), rootOf(file("libA/pkg/keywords.resource")))
    }

    // as in VS Code with several workspace folders
    fun testAFileOutsideEveryModuleWithoutOneModuleHoldingItGetsNoRootWithSeveralModules() {
        moduleWithLibraries("b", "libShared")
        moduleWithLibraries("c", "libShared")

        assertNull(rootOf(file("libShared/pkg/keywords.resource")))
        assertNull(rootOf(file("elsewhere/keywords.resource")))
    }

    // the default module of the test project is its only one
    fun testAFileOutsideTheOnlyModuleGoesToThatModule() {
        PsiTestUtil.addContentRoot(module, file("main/"))

        assertEquals(rootNamed(module.name, "main"), rootOf(file("elsewhere/keywords.resource")))
    }
}
