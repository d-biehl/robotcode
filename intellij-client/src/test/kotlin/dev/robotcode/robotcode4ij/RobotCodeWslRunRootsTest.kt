package dev.robotcode.robotcode4ij

import com.intellij.execution.configurations.runConfigurationType
import com.intellij.execution.executors.DefaultRunExecutor
import com.intellij.execution.runners.ExecutionEnvironmentBuilder
import com.intellij.execution.target.TargetProgressIndicator
import com.intellij.execution.target.local.LocalTargetEnvironmentRequest
import com.intellij.openapi.application.WriteAction
import com.intellij.openapi.projectRoots.ProjectJdkTable
import com.intellij.openapi.roots.ModuleRootModificationUtil
import com.intellij.openapi.util.SystemInfo
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.testFramework.HeavyPlatformTestCase
import com.intellij.testFramework.PsiTestUtil
import com.jetbrains.python.sdk.PythonSdkType
import dev.robotcode.robotcode4ij.configuration.RobotCodeProjectConfiguration
import dev.robotcode.robotcode4ij.execution.RobotCodeConfigurationType
import dev.robotcode.robotcode4ij.execution.RobotCodeRunConfiguration
import dev.robotcode.robotcode4ij.execution.RobotCodeRunProfileState

/** The root entries of the Python path for the processes of a module and for a run with a WSL interpreter. */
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

    // the module's own interpreter is no WSL interpreter, so only the run's mapper gives the entries their form
    fun testAWslRunInAModuleWithoutAWslInterpreterGetsTheRootsInsideTheDistribution() {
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
        val factory = runConfigurationType<RobotCodeConfigurationType>().configurationFactories.first()
        val configuration = RobotCodeRunConfiguration(project, factory).apply {
            isUseModuleSdk = false
            this.sdk = sdk
        }
        val environment = project.robotCodeEnvironment
        val interpreter = pythonInterpreterOf(sdk)
        environment.checks.setState(interpreter, EnvironmentState.Checked(EnvironmentResult.Usable))
        environment.setWslSetup(interpreter, WslSetup("/mnt/", "/home/u/.cache/robotcode/intellij/1.0/bundled"))
        val executor = DefaultRunExecutor.getRunExecutorInstance()
        val state = configuration.getState(
            executor, ExecutionEnvironmentBuilder.create(project, executor, configuration).build()
        ) as RobotCodeRunProfileState
        val request = LocalTargetEnvironmentRequest()
        val words = state.commandWords(request)
        val prepared = request.prepareEnvironment(TargetProgressIndicator.EMPTY)

        val arguments = state.robotArguments(words).map { it.apply(prepared) }

        assertEquals(InterpreterKind.NONE, environment.interpreterOf(module).kind)
        val drive = folder.path.first().lowercaseChar()
        assertEquals(listOf("-P", "/mnt/$drive" + folder.path.drop(2)), arguments.take(2))
    }
}
