## ADDED Requirements

### Requirement: One discovery per module

The plugin SHALL run one full discovery for each module that contains Robot Framework suite or resource files or a `robot.toml` or `.robot.toml`, with the module's interpreter, its folder as working directory, its roots and its profile selection. The run markers of a file SHALL come from the discovery of its module; a file outside every module SHALL get none. A project with one module SHALL get one discovery, as before.

#### Scenario: Two modules with their own suites

- **WHEN** the modules `a` and `b` have their own interpreters, each a `robot.toml` with `paths = ["tests"]` and a suite in its folder `tests`
- **THEN** two discover processes run, each with the interpreter of its module in the module's folder, and the tests of both suites show run markers

#### Scenario: Suite moved to another module

- **WHEN** the user moves the suite of `a` to `b/tests`
- **THEN** its tests show run markers from the discovery of `b`, and the discovery of `a` no longer knows them

#### Scenario: Project with one module

- **WHEN** a project with one module is opened
- **THEN** one discover process runs, as before

## MODIFIED Requirements

### Requirement: Discovery runs again when its inputs change

The plugin SHALL run the full discovery of a module when:

- a suite file or a folder in the module is created, deleted, moved or renamed;
- a setting, its interpreter or its roots change the command line, environment or working directory of its discovery since its last one;

and of every module when:

- `robot.toml`, `.robot.toml`, `pyproject.toml`, `.gitignore` or `.robotignore` in the project is created, changed or deleted;
- the user chooses Tools | RobotCode | Refresh Robot Framework Tests.

#### Scenario: Profile selection

- **WHEN** the user selects another configuration profile for a module
- **THEN** one full discovery of that module runs with the new profile

#### Scenario: Ignore file

- **WHEN** the user adds a suite folder to `.robotignore` and saves it
- **THEN** one full discovery of each module runs, and the tests in that folder lose their run markers

#### Scenario: Deleted suite folder

- **WHEN** the user deletes a folder with suite files
- **THEN** a full discovery runs, and run markers and context runs no longer know the suites of that folder

#### Scenario: Refresh action

- **WHEN** the user chooses Tools | RobotCode | Refresh Robot Framework Tests
- **THEN** a full discovery of each module runs

#### Scenario: Interpreter of one module

- **WHEN** the discoveries of `a` and `b` have run and the user gives `b` another interpreter
- **THEN** only the discovery of `b` runs again, with the new interpreter

### Requirement: Discovery failures are reported

When the discovery of a module fails, because robotcode exits with an error or prints output that the plugin cannot read, the plugin SHALL keep that module's last successful result. Unless the module's selection names a profile that its `robot.toml` does not define, it SHALL show a RobotCode notification with the first lines of robotcode's error output, the module's name in a project with several, and the actions "Retry" and, when the module's folder has a `robot.toml`, "Open robot.toml".

#### Scenario: Syntax error in robot.toml

- **WHEN** the user saves robot.toml with a syntax error such as `output-dir = [`
- **THEN** one RobotCode notification shows robotcode's error about the invalid TOML file, the run markers of the last discovery stay, and idea.log gets no SEVERE entry from RobotCode

#### Scenario: Retry

- **WHEN** the user clicks "Retry" in the notification
- **THEN** a full discovery runs

#### Scenario: Syntax error in the robot.toml of one module

- **WHEN** the user saves `b/robot.toml` with a syntax error
- **THEN** one RobotCode notification names `b`, the run markers of both modules stay as they were, and "Open robot.toml" opens `b/robot.toml`

### Requirement: Discovery arguments from the Robot settings

After the discover subcommand, the full discovery and the discovery of a single suite file SHALL pass `--rpa` or `--norpa` for "Mode" unless it is "Default", `-P` for each entry of "Python path" and then for each root that the switches of the "Robot" page add, `--language` for each language, and the args. Variables, variable files and environment variables of the "Robot" page SHALL NOT be passed to discovery, as in VS Code.

#### Scenario: Settings for discovery

- **WHEN** "Mode" is "RPA", "Python path" is `libs`, both root switches are off, "Languages" is `de`, and "Args" is `--exclude wip`
- **THEN** the full discovery's command line contains `--rpa -P libs --language de --exclude wip` after the discover subcommand

#### Scenario: Roots for discovery

- **WHEN** "Python path" is `libs`, and a module has the content root `/p` and the source root `/p/src`, with both switches on
- **THEN** the command line of that module's full discovery contains `-P libs -P /p -P /p/src` after the discover subcommand

### Requirement: A discovery that fails because of the selection reports the selection

When the discovery of a module fails while the module's selection names a profile or pattern that selects no profile of its `robot.toml`, the plugin SHALL show the notification about the selected profile instead of the notification about the failed discovery.

#### Scenario: Selection with a renamed profile

- **WHEN** `dev` is selected, `robot.toml` renames it to `development`, and discovery runs
- **THEN** one notification names `dev`, with "Remove from Selection" and "Select Configuration Profiles...", and no notification about the failed discovery appears
