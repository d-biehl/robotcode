package dev.robotcode.robotcode4ij

import com.intellij.openapi.application.WriteAction
import com.intellij.openapi.projectRoots.ProjectJdkTable
import com.intellij.openapi.roots.ModuleRootModificationUtil
import com.intellij.openapi.util.SystemInfo
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.testFramework.HeavyPlatformTestCase
import com.intellij.testFramework.PsiTestUtil
import com.jetbrains.python.sdk.PythonSdkType
import dev.robotcode.robotcode4ij.configuration.RobotCodeProjectConfiguration

/** The root entries of the Python path in a module with a WSL interpreter, for its own processes and for a run. */
class RobotCodeWslRunRootsTest : HeavyPlatformTestCase() {

    // a run's interpreter may be a local one, so a run takes the entries as the IDE shows them
    fun testARunTakesTheRootsAsIdePathsAndTheModulesProcessesThePathsInsideTheDistribution() {
        // the platform recognizes a WSL Python added as a local interpreter only on Windows
        if (!SystemInfo.isWindows) {
            return
        }
        val folder = LocalFileSystem.getInstance().refreshAndFindFileByIoFile(createTempDirectory())!!
        PsiTestUtil.addContentRoot(module, folder)
        val sdk = ProjectJdkTable.getInstance().createSdk("WSL Python", PythonSdkType.getInstance())
        val modificator = sdk.sdkModificator
        modificator.homePath = "//wsl.localhost/Ubuntu/usr/bin/python3"
        WriteAction.run<Throwable> {
            modificator.commitChanges()
            ProjectJdkTable.getInstance().addJdk(sdk, testRootDisposable)
        }
        ModuleRootModificationUtil.setModuleSdk(module, sdk)
        val state = RobotCodeProjectConfiguration.getInstance(project).state
        val drive = folder.path.first().lowercaseChar()

        assertEquals(InterpreterKind.WSL, project.robotCodeEnvironment.interpreterOf(module).kind)
        assertEquals(listOf(folder.path), project.ideRootPythonPath(state, module))
        assertEquals(listOf("/mnt/$drive" + folder.path.drop(2)), project.rootPythonPath(state, module))
    }
}
