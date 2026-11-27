## ADDED Requirements

### Requirement: The banner follows the interpreter of the file's module

The banner on a Robot file SHALL name the result of the interpreter of the module the file belongs to, and its Retry SHALL check that interpreter again. In a project with several modules, its text SHALL name the module. A Robot file of a module whose interpreter is usable SHALL show no banner, also when another module's interpreter is not usable.

#### Scenario: One module without Robot Framework

- **WHEN** the interpreter of `a` has Robot Framework and that of `b` has none, and a Robot file of each module is open
- **THEN** only the file of `b` shows the banner, and it says that Robot Framework is not installed in the Python interpreter of the module `b`

### Requirement: Each module uses its own interpreter

The language server, the test discovery and the profile list of a module SHALL use the module's Python interpreter, its own or the inherited one. A module without one SHALL get the result that no interpreter is configured. A project with one module SHALL use that module's interpreter, as before.

#### Scenario: Two modules with their own interpreters

- **WHEN** the modules `a` and `b` both contain Robot Framework files and have different interpreters, and the project is opened for the first time
- **THEN** no notification asks for a module, and the language server and the discovery of each module run with its interpreter

#### Scenario: Project with one module

- **WHEN** a PyCharm project with one module and its interpreter is opened
- **THEN** the language server and discovery run with that interpreter, without waiting for the indexing of the project, as before

## MODIFIED Requirements

### Requirement: Run markers only with a usable interpreter

When the result of the check of a module's interpreter becomes not usable, a problem or a failed check, the plugin SHALL remove the run markers of the tests and suites of the modules with that interpreter; the markers of the other modules SHALL stay. When the interpreter becomes usable again, the markers SHALL appear again after the discovery that then runs. While a check is running, the markers SHALL stay as they are.

#### Scenario: Robot Framework removed from the interpreter

- **WHEN** a Robot Framework file shows run markers, and the project is switched to an interpreter without Robot Framework
- **THEN** the run markers disappear from the open file, and the banner says that Robot Framework is not installed

#### Scenario: Check failed

- **WHEN** a Robot Framework file shows run markers, and the check of a newly chosen interpreter times out
- **THEN** the run markers disappear, and the banner says that the check failed

#### Scenario: Usable again

- **WHEN** the markers were removed because Robot Framework was missing, and Robot Framework is then installed and the interpreter's paths are refreshed
- **THEN** discovery runs, and the run markers appear again without reopening the file

#### Scenario: Switching between usable interpreters

- **WHEN** the project is switched from one usable interpreter to another
- **THEN** the run markers stay while the new interpreter is checked

#### Scenario: One module without Robot Framework

- **WHEN** Robot files of `a` and `b` show run markers, and `b` is switched to an interpreter without Robot Framework
- **THEN** the run markers disappear from the files of `b` and stay in those of `a`

## REMOVED Requirements

### Requirement: One interpreter for the project

**Reason**: Each module is a Robot Framework project of its own and uses its own interpreter, see "Each module uses its own interpreter"; a run configuration takes the interpreter of its module, see `intellij-run-configurations`.

**Migration**: None; a project with one module uses its interpreter as before.

### Requirement: Several modules: Robot Framework projects are detected

**Reason**: Without a chosen module nothing needs the detection; the modules whose language servers and discoveries start at opening are those with Robot Framework files or a `robot.toml`.

**Migration**: None.

### Requirement: Several Robot Framework modules: the user is asked

**Reason**: The language servers and discoveries of all such modules start without a choice.

**Migration**: None; the notification no longer appears.

### Requirement: Several modules: the user's choice

**Reason**: There is no choice of a module any more.

**Migration**: The "General" page no longer shows "Module for RobotCode", and the stored choice in `.idea/workspace.xml` is dropped at its next save.
