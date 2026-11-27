## ADDED Requirements

### Requirement: A run runs in the module of what it runs

A configuration that the plugin creates for a test, task, suite, file or folder SHALL get the module of that file or folder, and SHALL run with the module's interpreter, its roots and the result of its discovery. A configuration added in the Run/Debug Configurations dialog and the configuration template SHALL get the first module that contains Robot Framework files, and without one the first module of the project.

#### Scenario: Gutter run in the second module

- **WHEN** the modules `a` and `b` have their own interpreters, and the user runs a test of `b` from the gutter
- **THEN** the configuration's module is `b`, the run uses the interpreter of `b`, and the test runs

#### Scenario: Configuration added in the dialog

- **WHEN** the user adds a Robot Framework run configuration in the Run/Debug Configurations dialog of that project
- **THEN** its module is `a`, the first module with Robot Framework files

### Requirement: An empty working directory is the module's folder

A run whose configuration leaves the working directory empty SHALL start in the folder of the configuration's module, its first content root, so that the module's `robot.toml` applies.

#### Scenario: robot.toml of the second module

- **WHEN** `b/robot.toml` sets a variable that a test of `b` logs, and the user runs that test from the gutter
- **THEN** the run starts in the folder `b`, and the log shows the value from `b/robot.toml`

#### Scenario: Project with one module

- **WHEN** the project has one module with the project folder as content root, and the user runs a test from the gutter
- **THEN** the run starts in the project folder, as before

## MODIFIED Requirements

### Requirement: Runs use the configuration's interpreter and environment

A run SHALL start the bundled `robotcode` with the configuration's Python interpreter, interpreter options, working directory and environment, prepared the way PyCharm prepares its own Python runs, including the activation of a virtualenv or conda interpreter. Without changes in the editor, a run SHALL use the Python interpreter of the configuration's module, the module's folder as working directory and no `PYTHONPATH` entries from the project's roots, as runs did before.

#### Scenario: Defaults

- **WHEN** the user runs a test from the gutter in a project with one module and its Python interpreter
- **THEN** the run uses that interpreter, starts in the project folder, and `PYTHONPATH` gets no entry from the project's roots

#### Scenario: Content roots on the Python path

- **WHEN** the user enables adding content roots to `PYTHONPATH` and runs a suite that imports a Python library from a content root that is not on the Python path otherwise
- **THEN** the library is imported and the suite runs

### Requirement: The files and folders target

A run with the "Files and folders" target SHALL pass the listed files and folders to Robot Framework as paths, after all options. With an empty list, it SHALL pass no paths, so that the paths of the selected `robot.toml` configuration apply, or the working directory when it sets none. New configurations SHALL start with an empty list. The editor SHALL say what an empty list runs, that given paths replace the paths of `robot.toml`, and that the top-level suite is then named after the given path.

#### Scenario: New configuration

- **WHEN** the user adds a new Robot Framework run configuration and runs it without changes
- **THEN** every test of the configured paths runs

#### Scenario: One suite file

- **WHEN** the target is "Files and folders" with `tests/other.robot` and the user runs the configuration
- **THEN** only the tests of `tests/other.robot` run, and the top-level suite in the test tree is named after that file

#### Scenario: No paths

- **WHEN** the user chooses "Files and folders" and leaves the list empty
- **THEN** the editor shows no warning, and a run covers the paths of `robot.toml`

### Requirement: Several selected items run together

When several suite files, folders or results-tree nodes of one module are selected and the user chooses Run or Debug, the plugin SHALL create one configuration for all of them. It SHALL leave out duplicates and items whose parent is also selected. The configuration SHALL be named after the number of items, for example "Robot: 2 items". For items of several modules, the plugin SHALL NOT offer a Robot Framework run.

#### Scenario: Two suite files

- **WHEN** the user selects `tests/sample.robot` and `tests/other.robot` in the Project view and chooses Run
- **THEN** one run executes the tests of both files, in a configuration named "Robot: 2 items"

#### Scenario: Folder and a file inside it

- **WHEN** the user selects the folder `tests` and the file `tests/sample.robot` and chooses Run
- **THEN** the run's configuration selects only the folder suite `tests`

#### Scenario: Items of two modules

- **WHEN** the user selects a suite file of `a` and one of `b` in the Project view
- **THEN** the context menu offers no Robot Framework run or debug for them

### Requirement: The configuration profiles option

The editor of a Robot Framework run configuration SHALL offer "Configuration profiles" under "Modify options", in its Robot Framework section, with the choices "Module selection", "Default profiles of robot.toml" and "Custom". For "Custom", the editor SHALL show the chosen profile names and a "Select..." button that opens the profile list of the configuration's module with the configuration's names as the selection; confirming the list SHALL put the checked names into the editor.

#### Scenario: Custom profiles survive a restart

- **WHEN** the user shows "Configuration profiles" through "Modify options", chooses "Custom", checks `ci` in the list, applies and restarts the IDE
- **THEN** the editor shows "Custom" with `ci`, and a run of the configuration contains `-p ci`

### Requirement: Configuration profiles of earlier and shared configurations

A configuration stored before "Configuration profiles" existed SHALL open with "Module selection". A configuration stored as a project file SHALL hold a choice other than "Module selection" together with its profile names.

#### Scenario: Stored as a project file

- **WHEN** a configuration with the choice "Custom" and `ci` is stored as a project file
- **THEN** the file under `.run/` holds the choice and `ci`

#### Scenario: Configuration of an earlier version

- **WHEN** a configuration saved before this option existed is opened
- **THEN** its choice is "Module selection"
