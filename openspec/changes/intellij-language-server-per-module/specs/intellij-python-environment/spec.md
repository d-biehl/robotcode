## ADDED Requirements

### Requirement: The banner follows the interpreter of the file's module

The banner on a Robot file SHALL name the result of the interpreter of the module the file belongs to, and its Retry SHALL check that interpreter again. A Robot file of a module whose interpreter is usable SHALL show no banner, also when another module's interpreter is not usable.

#### Scenario: One module without Robot Framework

- **WHEN** the interpreter of `a` has Robot Framework and that of `b` has none, and a Robot file of each module is open
- **THEN** only the file of `b` shows the banner, and it says that Robot Framework is not installed

## MODIFIED Requirements

### Requirement: One interpreter for the project

The plugin SHALL use one Python interpreter per project for test discovery, the list of configuration profiles and as the default of new Robot Framework run configurations and their template; the language server of each module uses the module's own interpreter. A module counts if it has a Python interpreter, its own or the inherited one. When exactly one module counts, the plugin SHALL use its interpreter. The plugin SHALL write the chosen interpreter and the reason to idea.log.

#### Scenario: Project with one module

- **WHEN** a PyCharm project with one module and its interpreter is opened
- **THEN** the language server and discovery run with that interpreter, without waiting for the indexing of the project, as before

#### Scenario: New run configuration

- **WHEN** the user adds a new Robot Framework run configuration in the project with "ModuleA" and "ModuleB" from the second scenario
- **THEN** its interpreter is the interpreter of "ModuleB"

### Requirement: Several Robot Framework modules: the user is asked

When the detection finds several Robot Framework projects, the plugin SHALL ask the user to choose one of them in a notification, and SHALL NOT start test discovery until a module is chosen. The language servers of the modules SHALL start without waiting for the choice.

#### Scenario: Several Robot Framework modules

- **WHEN** "ModuleA" and "ModuleB" both contain Robot Framework files and the project is opened for the first time
- **THEN** a notification asks the user to choose between "ModuleA" and "ModuleB", the language servers of both modules start, each with its own interpreter, no discovery runs, and after the user chooses "ModuleB" discovery starts with its interpreter

### Requirement: Several modules: the user's choice

When several modules count, the plugin SHALL use the module the user has chosen. It SHALL store the choice for the current user only, not in the project's shared settings. The "General" settings page SHALL show the chosen module and let the user change it while several modules count. The plugin SHALL determine the choice again when the chosen module no longer exists or no longer counts.

#### Scenario: Changing the module

- **WHEN** the user selects "ModuleA" instead of "ModuleB" on the "General" settings page and applies
- **THEN** discovery runs again with the interpreter of "ModuleA", and the language servers of both modules keep running without a restart

#### Scenario: Choice kept after a restart

- **WHEN** the IDE is restarted after "ModuleB" was chosen
- **THEN** the plugin uses "ModuleB" again without a notification, the project's `.idea/workspace.xml` holds the choice, and `.idea/robotcodeSettings.xml` does not

#### Scenario: Chosen module removed

- **WHEN** the user removes the chosen module from the project
- **THEN** the plugin determines the choice again as on the first opening
