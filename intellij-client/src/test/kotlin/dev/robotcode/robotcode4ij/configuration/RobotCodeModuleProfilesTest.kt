package dev.robotcode.robotcode4ij.configuration

import com.intellij.testFramework.fixtures.BasePlatformTestCase

/** The profile selection of a module, and the selection that earlier versions stored for the project. */
class RobotCodeModuleProfilesTest : BasePlatformTestCase() {

    private val settings get() = RobotCodePersonalConfiguration.getInstance(project)

    // the project lives on to the next test, its selections must not
    override fun tearDown() {
        try {
            settings.state.moduleProfiles = mutableListOf()
            settings.profiles = mutableListOf()
        } finally {
            super.tearDown()
        }
    }

    fun testAModuleWithoutASelectionOfItsOwnUsesTheSelectionOfAnEarlierVersion() {
        settings.profiles = mutableListOf("dev")

        assertEquals(listOf("dev"), settings.profilesOf(module))
    }

    fun testARenamedModuleKeepsItsSelection() {
        settings.setProfiles("old", listOf("ci"))

        settings.renameModule("old", "new")
        settings.renameModule("without a selection", "other")

        assertEquals(listOf("ci"), settings.profilesOf("new"))
        assertEquals(settings.profiles, settings.profilesOf("old"))
        assertEquals(settings.profiles, settings.profilesOf("other"))
    }

    fun testTheSelectionOfAModuleIsItsOwn() {
        settings.profiles = mutableListOf("dev")

        settings.setProfiles(module.name, listOf("ci"))
        settings.setProfiles("other", emptyList())

        assertEquals(listOf("ci"), settings.profilesOf(module))
        // an empty selection of its own is no fallback to the earlier one: the default-profiles apply
        assertEquals(emptyList<String>(), settings.profilesOf("other"))
        assertEquals(listOf("dev"), settings.profilesOf("without a selection"))
        assertEquals(listOf("dev"), settings.profiles)
    }
}
