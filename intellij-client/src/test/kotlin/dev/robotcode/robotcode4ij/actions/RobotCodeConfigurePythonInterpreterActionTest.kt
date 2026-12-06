package dev.robotcode.robotcode4ij.actions

import com.intellij.openapi.extensions.ExtensionPointName
import com.intellij.openapi.module.Module
import com.intellij.openapi.options.Configurable
import com.intellij.openapi.roots.OrderEntry
import com.intellij.openapi.roots.ui.configuration.ProjectSettingsService
import com.intellij.testFramework.ExtensionTestUtil
import com.intellij.testFramework.fixtures.BasePlatformTestCase
import com.intellij.testFramework.replaceService

/** Where the action leads in an IDE without PyCharm's Python Interpreter page, such as IntelliJ IDEA. */
class RobotCodeConfigurePythonInterpreterActionTest : BasePlatformTestCase() {

    private val opened = mutableListOf<String>()

    override fun setUp() {
        super.setUp()
        val withoutPyCharmsPage = Configurable.PROJECT_CONFIGURABLE.getExtensions(project)
            .filter { it.id != "com.jetbrains.python.configuration.PyActiveSdkModuleConfigurable" }
        ExtensionTestUtil.maskExtensions(
            ExtensionPointName(Configurable.PROJECT_CONFIGURABLE.name), withoutPyCharmsPage, testRootDisposable,
            areaInstance = project
        )
        project.replaceService(ProjectSettingsService::class.java, object : ProjectSettingsService() {
            override fun openProjectSettings() {
                opened += "project"
            }

            override fun openModuleDependenciesSettings(module: Module, orderEntry: OrderEntry?) {
                opened += "dependencies of ${module.name}"
            }
        }, testRootDisposable)
    }

    fun testAModuleOpensItsDependenciesWithTheModuleSdk() {
        RobotCodeConfigurePythonInterpreterAction.showPythonInterpreterSettings(project, module)

        assertEquals(listOf("dependencies of ${module.name}"), opened)
    }

    fun testWithoutAModuleTheProjectSettingsOpen() {
        RobotCodeConfigurePythonInterpreterAction.showPythonInterpreterSettings(project, null)

        assertEquals(listOf("project"), opened)
    }
}
