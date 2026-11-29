package dev.robotcode.robotcode4ij.execution

import com.intellij.execution.configurations.runConfigurationType
import com.intellij.openapi.util.JDOMUtil
import com.intellij.testFramework.fixtures.BasePlatformTestCase
import dev.robotcode.robotcode4ij.InterpreterKind
import dev.robotcode.robotcode4ij.PythonInterpreter
import org.jdom.Element

class RobotCodeRunConfigurationPersistenceTest : BasePlatformTestCase() {

    private val factory get() = runConfigurationType<RobotCodeConfigurationType>().configurationFactories.first()

    private fun newConfiguration() = RobotCodeRunConfiguration(project, factory)

    private fun roundTrip(configuration: RobotCodeRunConfiguration): RobotCodeRunConfiguration {
        val element = Element("configuration")
        configuration.writeExternal(element)
        return newConfiguration().apply { readExternal(element) }
    }

    private fun item(kind: String?, name: String) = RobotRunSelectionItem().apply {
        this.kind = kind
        this.name = name
        relSource = "tests/sample.robot"
        suite = "Project.Tests.Sample"
        suiteRelSource = "tests/sample.robot"
    }

    private fun assertSameTarget(expected: RobotCodeRunConfiguration, actual: RobotCodeRunConfiguration) {
        assertEquals(expected.options.targetKind, actual.options.targetKind)
        assertEquals(expected.options.targetPaths, actual.options.targetPaths)
        assertEquals(expected.options.topLevelSuite, actual.options.topLevelSuite)
        assertEquals(expected.options.selection, actual.options.selection)
    }

    fun testEachTargetSurvivesWritingAndCloning() {
        val targets = listOf<RobotCodeRunConfiguration.() -> Unit>(
            { options.targetKind = RobotRunTargetKind.PATHS },
            {
                options.targetKind = RobotRunTargetKind.PATHS
                options.targetPaths = mutableListOf("tests/other.robot", "C:\\Robot Tests\\a b.robot")
            },
            {
                options.targetKind = RobotRunTargetKind.SELECTION
                options.topLevelSuite = "Project"
                options.selection = mutableListOf(
                    item("test", "Project.Tests.Sample.First Test Passes"), item(null, "Project.Tests.Other")
                )
            },
        )
        for (target in targets) {
            val configuration = newConfiguration().apply(target)

            assertSameTarget(configuration, roundTrip(configuration))
            assertSameTarget(configuration, configuration.clone() as RobotCodeRunConfiguration)
        }
    }

    private fun RobotCodeRunConfigurationOptions.runDebugOptions() = listOf(
        wrapper, wrapperCommand, robotCodeArguments, outputMessages, outputLog, outputTimestamps, attachPython,
        openOutputAfterRun, stopOnEntry, connectionTimeout, debuggerArguments
    )

    fun testNewConfigurationsLeaveTheRunAndDebugOptionsToTheProject() {
        val options = newConfiguration().options

        assertEquals(
            listOf(
                RobotRunWrapper.INHERIT, null, null, RobotRunSwitch.INHERIT, RobotRunSwitch.INHERIT,
                RobotRunSwitch.INHERIT, RobotRunSwitch.INHERIT, RobotRunOpenOutput.INHERIT, false, 0, null
            ),
            options.runDebugOptions()
        )
    }

    fun testRunAndDebugOptionsSurviveWritingAndCloning() {
        val configuration = newConfiguration().apply {
            options.wrapper = RobotRunWrapper.CUSTOM
            options.wrapperCommand = "xvfb-run -a \"C:\\Program Files\\wrap.cmd\""
            options.robotCodeArguments = "--verbose"
            options.outputMessages = RobotRunSwitch.ON
            options.outputLog = RobotRunSwitch.OFF
            options.outputTimestamps = RobotRunSwitch.ON
            options.attachPython = RobotRunSwitch.ON
            options.openOutputAfterRun = RobotRunOpenOutput.LOG
            options.stopOnEntry = true
            options.connectionTimeout = 30
            options.debuggerArguments = "--group-output"
        }

        for (copy in listOf(roundTrip(configuration), configuration.clone() as RobotCodeRunConfiguration)) {
            assertEquals(configuration.options.runDebugOptions(), copy.options.runDebugOptions())
        }
    }

    fun testAttachPythonIsWrittenOnlyWhenTheConfigurationSetsIt() {
        val element = Element("configuration")
        newConfiguration().writeExternal(element)

        val text = JDOMUtil.write(element)
        assertFalse(text, text.contains("attachPython"))
        val copy = newConfiguration()
        copy.readExternal(element)
        assertEquals(RobotRunSwitch.INHERIT, copy.options.attachPython)
    }

    private fun RobotCodeRunConfigurationOptions.robotOptions() = listOf(
        robotArguments, variables, variableFiles, pythonPath, languages, includeTags, excludeTags, outputDir, mode,
        dryRun
    )

    fun testRobotFrameworkOptionsSurviveWritingAndCloning() {
        val configuration = newConfiguration().apply {
            options.robotArguments = "--loglevel DEBUG --metadata \"Build:1 2\""
            options.variables = linkedMapOf("NAME" to "x", "URL" to "http://host:8080")
            options.variableFiles = mutableListOf("vars.py", "C:\\My Vars\\more.yaml")
            options.pythonPath = mutableListOf("lib", "\$ProjectFileDir\$/resources")
            options.languages = mutableListOf("de", "fi")
            options.includeTags = mutableListOf("smoke", "my tag")
            options.excludeTags = mutableListOf("slow")
            options.outputDir = "\$ProjectFileDir\$/out3"
            options.mode = RobotRunMode.RPA
            options.dryRun = true
        }

        for (copy in listOf(roundTrip(configuration), configuration.clone() as RobotCodeRunConfiguration)) {
            assertEquals(configuration.options.robotOptions(), copy.options.robotOptions())
            assertEquals(listOf("NAME", "URL"), copy.options.variables.keys.toList())
        }
    }

    fun testConfigurationWithoutRobotFrameworkOptionsWritesNone() {
        val element = Element("configuration")
        newConfiguration().writeExternal(element)

        val text = JDOMUtil.write(element)
        val names = listOf(
            "robotArguments", "variables", "variableFiles", "pythonPath", "languages", "includeTags", "excludeTags",
            "outputDir", "mode", "dryRun", "profilesKind", "profiles"
        )
        for (name in names) {
            assertFalse("$name in $text", text.contains("\"$name\"") || text.contains("<$name"))
        }
        assertEquals(RobotRunMode.INHERIT, newConfiguration().options.mode)
        assertEquals(RobotRunProfilesKind.PROJECT, newConfiguration().options.profilesKind)
    }

    fun testEachProfilesKindSurvivesWritingAndCloning() {
        val choices = listOf(
            RobotRunProfilesKind.PROJECT to listOf(),
            RobotRunProfilesKind.DEFAULTS to listOf(),
            RobotRunProfilesKind.CUSTOM to listOf("ci", "my profile"),
            RobotRunProfilesKind.CUSTOM to listOf()
        )
        for ((kind, names) in choices) {
            val configuration = newConfiguration().apply {
                options.profilesKind = kind
                options.profiles = names.toMutableList()
            }

            for (copy in listOf(roundTrip(configuration), configuration.clone() as RobotCodeRunConfiguration)) {
                assertEquals("$kind $names", kind, copy.options.profilesKind)
                assertEquals("$kind $names", names, copy.options.profiles)
            }
        }
    }

    // a configuration stored as a project file says which profiles it selects
    fun testCustomProfilesAreWrittenWithTheirKind() {
        val element = Element("configuration")
        newConfiguration().apply {
            options.profilesKind = RobotRunProfilesKind.CUSTOM
            options.profiles = mutableListOf("ci")
        }.writeExternal(element)

        val text = JDOMUtil.write(element)

        assertTrue(text, text.contains("name=\"profilesKind\" value=\"CUSTOM\""))
        assertTrue(text, text.contains("<profile value=\"ci\" />"))
    }

    fun testPyCharmFieldsSurviveNextToTheTarget() {
        val configuration = newConfiguration().apply {
            options.targetKind = RobotRunTargetKind.PATHS
            options.targetPaths = mutableListOf("tests")
            interpreterOptions = "-O"
            envs = mapOf("FOO" to "bar")
            workingDirectory = "/work"
            isUseModuleSdk = false
            sdkHome = "/usr/bin/python3"
        }

        for (copy in listOf(roundTrip(configuration), configuration.clone() as RobotCodeRunConfiguration)) {
            assertEquals("-O", copy.interpreterOptions)
            assertEquals("bar", copy.envs["FOO"])
            assertEquals("/work", copy.workingDirectory)
            assertFalse(copy.isUseModuleSdk)
            assertEquals("/usr/bin/python3", copy.sdkHome)
            assertSameTarget(configuration, copy)
        }
    }

    fun testNewConfigurationRunsAsBefore() {
        val configuration = newConfiguration()

        assertEquals(RobotRunTargetKind.PATHS, configuration.options.targetKind)
        assertEquals(listOf<String>(), configuration.options.targetPaths)
        assertTrue(configuration.isUseModuleSdk)
        assertEquals("", configuration.workingDirectory)
        assertFalse(configuration.shouldAddContentRoots())
        assertFalse(configuration.shouldAddSourceRoots())
    }

    fun testConfigurationOfVersion27OpensWithTheDefaults() {
        // as version 2.7 wrote a temporary configuration that a gutter run created
        val element = JDOMUtil.load(
            """
            <configuration name="Test First Test Passes" type="RobotCodeConfigurationType"
                           factoryName="ROBOT_FRAMEWORK_TEST" temporary="true">
              <method v="2" />
            </configuration>
            """.trimIndent()
        )

        val configuration = newConfiguration().apply { readExternal(element) }

        // PyCharm's editor cannot show a configuration without interpreter options
        assertEquals("", configuration.interpreterOptions)
        assertEquals(RobotRunProfilesKind.PROJECT, configuration.options.profilesKind)
        assertEquals(RobotRunTargetKind.PATHS, configuration.options.targetKind)
        assertEquals(listOf<String>(), configuration.options.targetPaths)
        assertTrue(configuration.isUseModuleSdk)
        assertEquals("", configuration.workingDirectory)
        assertFalse(configuration.shouldAddContentRoots())
        assertFalse(configuration.shouldAddSourceRoots())
    }

    fun testPythonPathOptionsThatTheUserSwitchedOnStayOn() {
        val configuration = newConfiguration().apply {
            setAddContentRoots(true)
            setAddSourceRoots(true)
        }

        val copy = roundTrip(configuration)

        assertTrue(copy.shouldAddContentRoots())
        assertTrue(copy.shouldAddSourceRoots())
    }

    fun testRemoteInterpretersAreRefused() {
        assertNotNull(interpreterRefusal(PythonInterpreter(InterpreterKind.REMOTE, "Docker", "/usr/bin/python3")))
        assertNull(interpreterRefusal(PythonInterpreter(InterpreterKind.LOCAL, "venv", "/work/.venv/bin/python")))
    }

    // the language server runs inside the distribution, runs do not yet
    fun testWslInterpretersAreRefusedForRuns() {
        val refusal = interpreterRefusal(PythonInterpreter(InterpreterKind.WSL, "WSL", "/usr/bin/python3"))

        assertEquals(interpreterRefusal(PythonInterpreter(InterpreterKind.REMOTE, "Docker", "/usr/bin/python3")), refusal)
        assertNotNull(refusal)
    }

    // the switches of the Robot page bring the roots as -P, so PyCharm's own options stay off
    fun testPyCharmsRootOptionsStayOffInANewConfiguration() {
        val configuration = newConfiguration()

        assertFalse(configuration.shouldAddContentRoots())
        assertFalse(configuration.shouldAddSourceRoots())
    }
}
