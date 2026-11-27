package dev.robotcode.robotcode4ij.execution

import com.intellij.execution.CantRunException
import com.intellij.execution.PsiLocation
import com.intellij.execution.actions.ConfigurationContext
import com.intellij.execution.actions.RunConfigurationProducer
import com.intellij.execution.configurations.RuntimeConfigurationError
import com.intellij.execution.configurations.runConfigurationType
import com.intellij.execution.executors.DefaultRunExecutor
import com.intellij.execution.runners.ExecutionEnvironmentBuilder
import com.intellij.openapi.actionSystem.ActionPlaces
import com.intellij.openapi.actionSystem.CommonDataKeys
import com.intellij.openapi.actionSystem.PlatformCoreDataKeys
import com.intellij.openapi.actionSystem.impl.SimpleDataContext
import com.intellij.openapi.application.WriteAction
import com.intellij.openapi.module.Module
import com.intellij.openapi.progress.runBlockingMaybeCancellable
import com.intellij.openapi.projectRoots.ProjectJdkTable
import com.intellij.openapi.projectRoots.Sdk
import com.intellij.openapi.roots.ModuleRootManager
import com.intellij.openapi.roots.ModuleRootModificationUtil
import com.intellij.openapi.vfs.LocalFileSystem
import com.intellij.psi.PsiElement
import com.intellij.psi.PsiFile
import com.intellij.psi.PsiManager
import com.intellij.testFramework.HeavyPlatformTestCase
import com.intellij.testFramework.IndexingTestUtil
import com.intellij.testFramework.PsiTestUtil
import com.jetbrains.python.sdk.PythonSdkType
import dev.robotcode.robotcode4ij.EnvironmentResult
import dev.robotcode.robotcode4ij.EnvironmentState
import dev.robotcode.robotcode4ij.InterpreterOwner
import dev.robotcode.robotcode4ij.detectRobotModules
import dev.robotcode.robotcode4ij.pythonInterpreterOf
import dev.robotcode.robotcode4ij.robotCodeEnvironment
import dev.robotcode.robotcode4ij.testing.RobotCodeTestItem
import dev.robotcode.robotcode4ij.testing.testManger
import dev.robotcode.robotcode4ij.testing.uri
import org.jdom.Element
import org.junit.Assert
import java.io.File

/**
 * Robot Framework run configurations in a project with several modules: a context configuration runs in the module of
 * what it runs, as in VS Code a run of a workspace folder's test, and a configuration added in the dialog gets the
 * first module.
 */
class RobotCodeRunConfigurationModulesTest : HeavyPlatformTestCase() {

    private val factory get() = runConfigurationType<RobotCodeConfigurationType>().configurationFactories.first()
    private val producer get() = RunConfigurationProducer.getInstance(RobotCodeRunConfigurationProducer::class.java)

    private lateinit var moduleA: Module
    private lateinit var moduleB: Module
    private lateinit var sdkB: Sdk

    // a registered Python interpreter whose path does not exist, so that its check starts no process
    private fun pythonSdk(name: String): Sdk {
        val sdk = ProjectJdkTable.getInstance().createSdk(name, PythonSdkType.getInstance())
        val modificator = sdk.sdkModificator
        modificator.homePath = File(createTempDirectory(), "python").path
        WriteAction.run<Throwable> {
            modificator.commitChanges()
            ProjectJdkTable.getInstance().addJdk(sdk, testRootDisposable)
        }
        return sdk
    }

    private fun moduleWith(name: String, sdk: Sdk, file: String, text: String): Module {
        val folder = File(project.basePath, name)
        File(folder, file).apply { parentFile.mkdirs() }.writeText(text)
        val module = createModule(name)
        PsiTestUtil.addContentRoot(module, LocalFileSystem.getInstance().refreshAndFindFileByIoFile(folder)!!)
        ModuleRootModificationUtil.setModuleSdk(module, sdk)
        return module
    }

    // "ModuleA" and "ModuleB", each with its interpreter and a suite
    override fun setUp() {
        super.setUp()
        moduleA = moduleWith("ModuleA", pythonSdk("Python A"), "tests/a.robot", SUITE)
        sdkB = pythonSdk("Python B")
        moduleB = moduleWith("ModuleB", sdkB, "tests/b.robot", SUITE)
        IndexingTestUtil.waitUntilIndexesAreReady(project)
        // as the language server manager finds them when the project opens
        runBlockingMaybeCancellable { project.detectRobotModules() }
    }

    private fun psiFile(module: Module, path: String): PsiFile {
        val root = ModuleRootManager.getInstance(module).contentRoots.single()
        return PsiManager.getInstance(project).findFile(root.findFileByRelativePath(path)!!)!!
    }

    // the model of the discovery of [module]: its workspace item, the top-level suite [topLevel], the suite of [file]
    private fun modelOf(module: Module, topLevel: String, file: String): Array<RobotCodeTestItem> {
        val suiteFile = psiFile(module, file).virtualFile
        val suite = RobotCodeTestItem(
            type = "suite", id = "$topLevel.Suite", name = "Suite", longname = "$topLevel.Suite", uri = suiteFile.uri,
            source = suiteFile.path
        )
        val top = RobotCodeTestItem(
            type = "suite", id = topLevel, name = topLevel, longname = topLevel, children = arrayOf(suite)
        )
        return arrayOf(
            RobotCodeTestItem(
                type = "workspace", id = module.name, name = module.name, longname = module.name,
                children = arrayOf(top)
            )
        )
    }

    private fun contextConfiguration(element: PsiElement): RobotCodeRunConfiguration? {
        val context = ConfigurationContext.createEmptyContextForLocation(PsiLocation(element))
        return producer.createConfigurationFromContext(context)?.configuration as? RobotCodeRunConfiguration
    }

    fun testAContextConfigurationRunsInTheModuleOfItsFile() {
        val configuration = contextConfiguration(psiFile(moduleB, "tests/b.robot"))!!

        assertEquals(moduleB, configuration.module)
        assertEquals(pythonInterpreterOf(sdkB), pythonInterpreterOf(configuration.sdk))
        assertEquals(
            File(project.basePath, "ModuleB").canonicalPath, File(configuration.workingDirectorySafe).canonicalPath
        )
    }

    fun testAContextConfigurationTakesTheSelectionFromTheDiscoveryOfItsModule() {
        val manager = project.testManger
        manager.setTestItemsForTests(modelOf(moduleA, "A", "tests/a.robot"), moduleA)
        manager.setTestItemsForTests(modelOf(moduleB, "B", "tests/b.robot"), moduleB)
        try {
            val configuration = contextConfiguration(psiFile(moduleB, "tests/b.robot"))!!

            assertEquals(RobotRunTargetKind.SELECTION, configuration.options.targetKind)
            assertEquals("B", configuration.options.topLevelSuite)
        } finally {
            manager.clearTestItems()
        }
    }

    // the default module of the test project comes first and has no Robot Framework files
    fun testConfigurationsAddedInTheDialogTheTemplateAndEarlierConfigurationsGetTheFirstRobotModule() {
        val configurations = mapOf(
            "new" to RobotCodeRunConfiguration(project, factory),
            "template" to factory.createTemplateConfiguration(project) as RobotCodeRunConfiguration,
            // earlier versions stored no interpreter options
            "earlier" to RobotCodeRunConfiguration(project, factory).apply { readExternal(Element("configuration")) }
        )

        for ((kind, configuration) in configurations) {
            assertEquals(kind, moduleA, configuration.module)
            assertTrue(kind, configuration.isUseModuleSdk)
        }
    }

    // the texts name the run configuration, before a run and when it starts
    fun testTextsNameTheRunConfiguration() {
        val environment = project.robotCodeEnvironment
        val notInstalled = EnvironmentState.Checked(EnvironmentResult.RobotNotInstalled)
        val configuration = RobotCodeRunConfiguration(project, factory).apply { module = moduleA }
        environment.checks.setState(pythonInterpreterOf(configuration.sdk), notInstalled)

        val problem = Assert.assertThrows(RuntimeConfigurationError::class.java) { configuration.checkConfiguration() }
        val error = Assert.assertThrows(CantRunException::class.java) {
            configuration.getState(
                DefaultRunExecutor.getRunExecutorInstance(),
                ExecutionEnvironmentBuilder.create(project, DefaultRunExecutor.getRunExecutorInstance(), configuration)
                    .build()
            )
        }

        val text = notInstalled.messageFor(InterpreterOwner.RunConfiguration)
        assertEquals(text, problem.localizedMessage)
        assertEquals(text, error.message)
    }

    fun testConfigurationThatStoresAnotherModuleKeepsIt() {
        val configuration = RobotCodeRunConfiguration(project, factory).apply { module = moduleA }
        val element = Element("configuration")
        configuration.writeExternal(element)

        val restored = RobotCodeRunConfiguration(project, factory).apply { readExternal(element) }

        assertEquals("ModuleA", restored.module?.name)
    }

    fun testNoContextRunForItemsOfSeveralModules() {
        val elements = arrayOf<PsiElement>(psiFile(moduleA, "tests/a.robot"), psiFile(moduleB, "tests/b.robot"))
        val data = SimpleDataContext.builder()
            .add(CommonDataKeys.PROJECT, project)
            .add(PlatformCoreDataKeys.PSI_ELEMENT_ARRAY, elements)
            .add(CommonDataKeys.PSI_ELEMENT, elements.first())
            .build()
        val context = ConfigurationContext.getFromContext(data, ActionPlaces.PROJECT_VIEW_POPUP)

        assertTrue(context.containsMultipleSelection())
        assertNull(producer.createConfigurationFromContext(context))
    }

    private companion object {
        const val SUITE = "*** Test Cases ***\nFirst\n    No Operation\n"
    }
}
