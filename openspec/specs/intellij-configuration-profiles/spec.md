# intellij-configuration-profiles Specification

## Purpose

Defines how users of the IntelliJ plugin select `robot.toml` configuration profiles, and how the selected profiles reach the language server, test discovery and runs.

## Requirements

### Requirement: Profile selection on the General page

The "General" page below the "Robot Framework" settings node SHALL show "Profiles", VS Code's `robotcode.profiles`, for each module with a profile selection, named after the module in a project with several: the selected profiles, or, without a selection, that the `default-profiles` of `robot.toml` apply. Its "Select..." button SHALL open the module's profile list. Applying the page SHALL store the choice, restart that module's language server and run its discovery again.

#### Scenario: Selecting a profile on the General page

- **WHEN** the user opens the profile list from the General page, checks `dev`, confirms and applies
- **THEN** the page shows `dev`, the language server restarts once with `-p dev`, and test discovery runs again with `-p dev`

#### Scenario: No selection

- **WHEN** no profile is selected
- **THEN** the General page says that the `default-profiles` of `robot.toml` apply

#### Scenario: Two modules on the General page

- **WHEN** the project has the modules `a` and `b`, both with Robot Framework files, and the user opens the General page
- **THEN** the page shows "Profiles" for `a` and for `b`, each with the module's own selection

### Requirement: Select Configuration Profiles action

Tools | RobotCode | Select Configuration Profiles... SHALL open the same profile list. In a project with several modules that have a profile selection, it SHALL first ask for the module, with the module of the file in the selected editor at the top. Confirming the list SHALL store the module's selection at once, restart its language server and run its discovery again. The action SHALL be disabled when no project is open.

#### Scenario: Selecting a profile from the Tools menu

- **WHEN** the user chooses Tools | RobotCode | Select Configuration Profiles..., checks `ci` and confirms
- **THEN** the selection is `ci`, the language server restarts with `-p ci`, and test discovery runs again with `-p ci`

#### Scenario: Choosing the module

- **WHEN** the project has the modules `a` and `b`, a Robot file of `b` is selected, and the user chooses Tools | RobotCode | Select Configuration Profiles...
- **THEN** a list of `a` and `b` opens with `b` at the top, and after the user chooses `b`, checks `ci` and confirms, the selection of `b` is `ci` and that of `a` is unchanged

### Requirement: The profile list

The profile list of a module SHALL be read with `robotcode profiles list`, with the module's interpreter in the module's folder, in the background, without blocking the IDE, with the module's selection passed as `-p`. The profile list SHALL offer every profile that `robotcode` lists without its option for hidden profiles, with the profile's description.

#### Scenario: Hidden profiles

- **WHEN** `robot.toml` defines the profiles `dev`, `ci` and the hidden profile `_base`
- **THEN** the list offers `dev` and `ci` with their descriptions, and not `_base`

#### Scenario: Profiles of the module's robot.toml

- **WHEN** the `robot.toml` of `a` defines `dev` and that of `b` defines `ci`, and the user opens the profile list of `b`
- **THEN** the list offers `ci` and not `dev`

### Requirement: Checked profiles in the profile list

The profile list SHALL check the profiles that `robotcode profiles list` reports as selected for the current selection, or, without a selection, for the `default-profiles` of `robot.toml`. Confirming the list SHALL store the checked profiles as the selection, also when nothing was selected and the checks are unchanged. Unchecking every profile SHALL store an empty selection, so that the `default-profiles` apply again.

#### Scenario: Default profiles are checked

- **WHEN** nothing is selected and `robot.toml` sets `default-profiles = ["dev"]`
- **THEN** the list opens with `dev` checked, and confirming it unchanged stores `dev` as the selection

#### Scenario: Unchecking every profile

- **WHEN** `dev` is selected and the user unchecks it in the list and confirms
- **THEN** the selection is empty, and the language server, test discovery and runs get no `-p`

### Requirement: Messages and errors in the profile list

When `robotcode` reports messages instead of profiles, such as that no configuration file was found, the profile list SHALL show them. When the module's interpreter is not usable, the list SHALL show the text of the environment check, and when `robotcode` fails, the beginning of its error output.

#### Scenario: Project without profiles

- **WHEN** the project's `robot.toml` defines no profiles
- **THEN** the list shows the message from `robotcode` that no profiles are defined, and nothing can be checked

#### Scenario: Broken configuration file

- **WHEN** `robot.toml` contains a TOML syntax error and the user opens the list
- **THEN** the list shows the beginning of the error output of `robotcode`, and the selection stays unchanged

#### Scenario: Interpreter without Robot Framework

- **WHEN** the project's interpreter has no Robot Framework installed and the user opens the list
- **THEN** the list shows the text of the environment check that Robot Framework is not installed, nothing can be checked, and the selection stays unchanged

### Requirement: Profiles that no longer exist

When the profile list opens, every selected name or pattern that `robotcode profiles list` reports as selecting no profile SHALL leave the selection at once, also when the user then cancels the list, and the list SHALL name them. Opened from the General page or from the editor of a run configuration, they SHALL leave the choice shown there, which Apply stores.

#### Scenario: Renamed profile

- **WHEN** `dev` is selected, `robot.toml` renames it to `development`, and the user opens the list from the Tools menu and cancels it
- **THEN** the list said that `dev` was removed because `robot.toml` no longer defines it, the selection no longer contains `dev`, and the language server restarts without `-p dev`

#### Scenario: Renamed profile of a run configuration

- **WHEN** a configuration's choice is "Custom" with `dev`, `robot.toml` renames `dev` to `development`, and the user opens the list with "Select..." in the configuration's editor and cancels it
- **THEN** the list said that `dev` was removed, the editor no longer shows `dev`, and applying the configuration stores its names without `dev`

### Requirement: Names that still select a profile stay selected

Selected patterns and hidden profiles that select a profile SHALL stay in the selection when the profile list opens. When the list cannot be read, nothing SHALL be removed, so that a selection is not lost.

#### Scenario: Pattern in the selection

- **WHEN** `ci-*` and `typo` are selected, `robot.toml` defines `ci-linux` and `ci-win`, and the user opens the list from the Tools menu
- **THEN** only `typo` leaves the selection, and the list names only `typo`

### Requirement: Selected profiles reach every robotcode process

The language server and both kinds of test discovery of a module, its profile list, and runs whose configuration uses "Module selection" SHALL get `-p <name>` for each profile selected for that module, after the plugin's own global options of the `robotcode` command line. Without a selection, they SHALL get no `-p`, so that `robot.toml`'s `default-profiles` apply.

#### Scenario: Selected profile in a run

- **WHEN** `dev` is selected and the user runs a test from its gutter icon, and the test logs a variable that only profile `dev` sets
- **THEN** the run's command line contains `-p dev`, and the log shows the value from profile `dev`

#### Scenario: No selection uses default-profiles

- **WHEN** nothing is selected and `robot.toml` sets `default-profiles = ["dev"]`
- **THEN** the command lines of the language server, test discovery and runs contain no `-p`, and the run uses the values of profile `dev`

### Requirement: The selection is personal

The profile selection of each module SHALL be stored for the current user, in the project's workspace file `.idea/workspace.xml`. It SHALL NOT be written to the shared settings file `.idea/robotcodeSettings.xml`. A module without a selection of its own SHALL use the selection that an earlier version stored for the project.

#### Scenario: Selection survives a restart

- **WHEN** the user selects `dev` and restarts the IDE
- **THEN** the General page shows `dev`, `.idea/workspace.xml` holds it, and `.idea/robotcodeSettings.xml` does not

#### Scenario: Selection of an earlier version

- **WHEN** an earlier version stored the selection `dev` for a project with the modules `a` and `b`, and the project is opened
- **THEN** the General page shows `dev` for both modules, and both language servers get `-p dev`

### Requirement: Profiles per run configuration

Every Robot Framework run configuration SHALL have one of three profile choices: "Module selection", the selection of the configuration's module, "Default profiles of robot.toml", or "Custom" with a list of profile names. New configurations and the configuration template SHALL start with "Module selection".

#### Scenario: Gutter runs follow the project selection

- **WHEN** the selection of the module is `dev` and the template is unchanged, and the user runs a test of that module from the gutter
- **THEN** the run's command line contains `-p dev`

#### Scenario: Gutter runs in two modules

- **WHEN** `dev` is selected for `a` and `ci` for `b`, and the user runs a test of each module from the gutter
- **THEN** the run of the test of `a` contains `-p dev`, and that of `b` contains `-p ci`

### Requirement: The profile choice is resolved at the start of every run

At the start of every run, the plugin SHALL resolve the profile choice of the run configuration and pass `-p` for each resolved profile:

- "Module selection": the profiles selected for the configuration's module at that moment;
- "Default profiles of robot.toml": none, so that `default-profiles` applies;
- "Custom": each listed profile, and none when the list is empty.

#### Scenario: Custom profile instead of the project selection

- **WHEN** the module's selection is `dev`, a configuration's choice is "Custom" with `ci`, and the configuration runs a test that logs a variable that only profile `ci` sets
- **THEN** the run's command line contains `-p ci` and no `-p dev`, and the log shows the value from profile `ci`

#### Scenario: Changed project selection reaches an existing configuration

- **WHEN** a saved configuration's choice is "Module selection", and the user changes the selection of its module from `dev` to `ci` and runs the configuration without editing it
- **THEN** the run's command line contains `-p ci`

#### Scenario: Default profiles of robot.toml

- **WHEN** the module's selection is `dev`, `robot.toml` sets `default-profiles = ["ci"]`, and a configuration's choice is "Default profiles of robot.toml"
- **THEN** the run's command line contains no `-p`, and the run uses the values of profile `ci`

### Requirement: Warning for profiles that no longer exist

When the custom profiles of a configuration include a name that the last read profile list of its module does not contain, the run configuration dialog SHALL show a warning that names it, and the run widget SHALL mark the configuration's icon as it does for other problems. The check SHALL NOT start a process, and the warning SHALL NOT prevent the run.

#### Scenario: Renamed profile

- **WHEN** a configuration's choice is "Custom" with `dev`, and `robot.toml` renames `dev` to `development`
- **THEN** the run widget marks the configuration's icon, the run configuration dialog opened afterwards shows a warning that `robot.toml` no longer defines `dev`, and the configuration can still be run

### Requirement: Run or debug once with a chosen profile

"Run with Profile..." and "Debug with Profile..." SHALL be offered in the context menus of the editor and the Project view and in the gutter menu wherever the plugin offers to run a Robot Framework test, task, suite or folder. Each SHALL offer the profiles that the `robot.toml` of the module of what they run defines, without hidden profiles, and then run or debug what a context run of the same place runs, once, with `-p` for the chosen profile only.

#### Scenario: Debug a suite once with a profile

- **WHEN** the user chooses Debug with Profile... > `ci` in the Project view context menu of `tests/sample.robot`, which holds a Robot Framework breakpoint
- **THEN** the RobotCode debugger stops at the breakpoint in a run with `-p ci`

#### Scenario: Hidden profiles

- **WHEN** `robot.toml` defines the hidden profile `_base`
- **THEN** Run with Profile... and Debug with Profile... do not offer `_base`

### Requirement: A run with a chosen profile leaves the configurations unchanged

The tab of a run started with "Run with Profile..." or "Debug with Profile..." SHALL name the chosen profile. Saved and temporary configurations SHALL stay unchanged, and the run SHALL NOT add a configuration to the run widget.

#### Scenario: Run a test once with a profile

- **WHEN** the project selection is `dev`, a saved configuration runs "First Test Passes", and the user chooses Run with Profile... > `ci` in the gutter menu of that test
- **THEN** the test runs with `-p ci` in a tab whose title names `ci`, and the saved configuration still has its own profile choice

#### Scenario: Later gutter runs follow the project again

- **WHEN** the user ran a test once with `ci` and then runs it from the gutter with Run
- **THEN** the run's command line contains the project selection, not `-p ci`

### Requirement: The profile list stays current

The profiles of a module that "Run with Profile..." and "Debug with Profile..." offer, and the list that the warning for profiles that no longer exist checks against, SHALL be read in the background without blocking the IDE, and SHALL be read again as soon as the module's language server has started, for example after a change to `robot.toml`.

#### Scenario: New profile in robot.toml

- **WHEN** the user adds the profile `staging` to `robot.toml` and the language server restarts because of the change
- **THEN** Run with Profile... offers `staging`, without an IDE restart

### Requirement: A selected profile that does not exist is reported

When a module's language server has started and the module's selection names a profile or pattern that selects no profile of its `robot.toml`, the plugin SHALL show an error notification that names them, and the module in a project with several, with "Remove from Selection" and "Select Configuration Profiles...", once per start of that server. "Remove from Selection" SHALL remove them from the module's selection, which restarts its server and discovery like a change on the General page.

#### Scenario: Profile renamed in robot.toml

- **WHEN** `dev` is selected and `robot.toml` renames it to `development`
- **THEN** after the language server has started again, an error notification names `dev`, with "Remove from Selection" and "Select Configuration Profiles..."

#### Scenario: Remove from Selection

- **WHEN** the user clicks "Remove from Selection" in that notification
- **THEN** the selection no longer contains `dev`, the language server starts again without `-p dev`, and the run markers of the tests come back

#### Scenario: Valid selection

- **WHEN** every selected name selects a profile of `robot.toml`
- **THEN** no notification about the selection appears

#### Scenario: Profile missing in one module

- **WHEN** `dev` is selected for `a` and `b`, and only the `robot.toml` of `a` defines it
- **THEN** after the server of `b` has started, one notification names `dev` and `b`, and its "Remove from Selection" changes only the selection of `b`

### Requirement: The notification follows the selection

The notification SHALL name only names that its module's selection contains, and it SHALL expire once every selected name selects a profile again.

#### Scenario: Selection valid again

- **WHEN** the notification names `dev`, and `robot.toml` defines `dev` again
- **THEN** after the language server has started again, the notification is gone

#### Scenario: Profile in the extra arguments

- **WHEN** the extra arguments of the project's RobotCode settings contain `-p typo`, `dev` is selected, and `robot.toml` defines `dev` but no `typo`
- **THEN** no notification about the selection appears

### Requirement: A profile selection per module

Each module that contains Robot Framework suite or resource files or a `robot.toml` or `.robot.toml` SHALL have a profile selection of its own, which its language server, its test discovery, its profile list and the runs of its configurations use. A change of one module's selection SHALL restart only that module's language server and discovery.

#### Scenario: Different profiles in two modules

- **WHEN** the `robot.toml` of `a` defines `dev` and that of `b` defines `ci`, and the user selects `dev` for `a` and `ci` for `b`
- **THEN** the language server and the discovery of `a` get `-p dev`, those of `b` get `-p ci`, and no notification about a profile that does not exist appears

#### Scenario: Selection of one module changed

- **WHEN** the user changes the selection of `b`
- **THEN** only the language server of `b` restarts, and only the discovery of `b` runs again
