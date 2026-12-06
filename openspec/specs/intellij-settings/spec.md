# intellij-settings Specification

## Purpose

Defines the Robot Framework settings pages of the IntelliJ plugin and the settings the RobotCode language server receives from the plugin, so that the server behaves as with VS Code's defaults unless the user changes a setting.

## Requirements

### Requirement: Robot Framework settings node with an Editing page

The IntelliJ plugin SHALL provide a "Robot Framework" node under Settings | Languages & Frameworks for every project, with an "Editing" sub-page. While the node has no settings of its own, its page SHALL list its sub-pages instead of showing text. No RobotCode settings page SHALL show a work-in-progress notice or a field that has no effect. Every setting SHALL have a description in plain text, without markdown syntax.

#### Scenario: Opening the settings

- **WHEN** the user opens Settings | Languages & Frameworks | Robot Framework
- **THEN** the page lists the Editing sub-page, the tree shows the Editing sub-page below the node, and neither page shows a work-in-progress notice or the former "Arguments" and "Mode" fields

#### Scenario: Searching for a setting

- **WHEN** the user types "Header Style" into the search field of the settings dialog
- **THEN** the Editing sub-page of the Robot Framework node is found

### Requirement: The language server receives the complete settings tree

The plugin SHALL answer the language server's `workspace/configuration` requests, and send `workspace/didChangeConfiguration`, with one complete `robotcode` settings tree. The tree SHALL contain every setting that VS Code offers in the sections the server reads: the value from the settings pages where the plugin offers the setting, and VS Code's default otherwise.

#### Scenario: Every section is answered

- **WHEN** the language server requests `robotcode`, `robotcode.robot`, `robotcode.analysis`, `robotcode.analysis.cache`, `robotcode.analysis.robot`, `robotcode.analysis.diagnosticModifiers`, `robotcode.completion`, `robotcode.inlayHints`, `robotcode.robocop`, `robotcode.documentationServer` or `robotcode.experimental`
- **THEN** the plugin answers with an object, not with `null`

#### Scenario: Defaults of a project without RobotCode settings

- **WHEN** the settings tree of a project without stored RobotCode settings is compared with VS Code's defaults for the same keys
- **THEN** both are equal, apart from `robotcode.documentationServer.startOnDemand`, which is `true`, and `robotcode.inlayHints.parameterNames` and `robotcode.inlayHints.namespaces`, which are `false`

#### Scenario: Default exclude patterns

- **WHEN** a project has no stored RobotCode settings
- **THEN** `robotcode.workspace.excludePatterns` holds VS Code's default patterns `.hatch/`, `.venv/`, `node_modules/`, `.pytest_cache/`, `__pycache__/`, `.mypy_cache/` and `.robotcode_cache/`, and the server does not load Robot Framework files below these folders

### Requirement: Value types in the settings tree

Values in the `robotcode` settings tree SHALL have the types the server parses: JSON booleans, integers, the exact enum strings, maps from strings to strings, and lists without `null` or empty entries.

#### Scenario: Value types

- **WHEN** the language server receives the `robotcode` settings tree
- **THEN** every boolean in it is a JSON boolean, every number is an integer, and no list holds `null` or an empty entry

### Requirement: Exceptions in the settings tree

The only exceptions to VS Code's defaults in the `robotcode` settings tree SHALL be `robotcode.documentationServer.startOnDemand`, which is always `true` because the plugin has no documentation viewer, and the two inlay hint flags, which are `false` unless the user switches them on. Settings that only the clients use, for example for the debugger, runs, profiles or the language server process, SHALL NOT be part of the tree.

#### Scenario: Documentation server on demand

- **WHEN** the language server starts in IntelliJ
- **THEN** it does not start its documentation server until something needs a documentation URL

#### Scenario: Settings only the clients use

- **WHEN** the language server requests the `robotcode` section
- **THEN** the answer holds no settings for the debugger, runs, profiles or the language server process

### Requirement: Completion settings take effect

The Editing page SHALL offer "Filter default language", "Header style", "Hide private keywords", "Hide deprecated keywords", "Suggest on indentation" and "Suggest on separator", and the language server SHALL use their values after the user applies them. The header style SHALL be sent only when it is not blank. Otherwise the server uses its default: `*** {name} ***` from Robot Framework 6 on, and `*** {name}s ***` before.

#### Scenario: Custom header style

- **WHEN** the user sets "Header style" to `*** {name}`, applies, and completes a section header in a suite file
- **THEN** the inserted header follows that style, for example `*** Test Cases`

#### Scenario: Blank header style

- **WHEN** the user clears "Header style" and applies
- **THEN** section header completion uses the server's default header style

#### Scenario: Filtering the default language

- **WHEN** "Filter default language" is on and a suite file starts with `Language: German`
- **THEN** section header completion offers the German headers, such as `*** Testfälle ***`, and no English ones

#### Scenario: Showing private keywords

- **WHEN** the user switches off "Hide private keywords", applies, and completes a keyword in a suite that imports a resource file with a private keyword
- **THEN** completion offers the private keyword, marked as private

#### Scenario: Hiding deprecated keywords

- **WHEN** the user switches on "Hide deprecated keywords" and applies
- **THEN** keyword completion offers no deprecated keywords

#### Scenario: Suggesting on indentation

- **WHEN** the user switches on "Suggest on indentation", applies, and types spaces at the start of an empty line in a test case
- **THEN** the completion list opens with keywords and control structures such as `FOR`

#### Scenario: Not suggesting on separator

- **WHEN** the user switches off "Suggest on separator", applies, and types spaces after `Log` in a test case
- **THEN** the completion list doesn't open by itself

### Requirement: Inlay hints are off by default

The inlay hints for parameter names and for namespaces SHALL be off by default, unlike in VS Code and on the language server: IntelliJ shows inlay hints all the time once they are on, and has no mode that shows them only while a key is held, as VS Code can. Each SHALL be possible to switch on from the Editing page. The Editing page SHALL point to Settings | Editor | Inlay Hints, where the display of the hints can be switched off as well.

#### Scenario: Project without RobotCode settings

- **WHEN** a project without stored RobotCode settings shows a keyword call with positional arguments, such as `Should Be Equal    ${a}    ${b}`
- **THEN** the editor shows no inlay hints

#### Scenario: Switching parameter names on

- **WHEN** the user switches on "Parameter names" on the Editing page and applies
- **THEN** the editor shows the parameter names of the arguments as inlay hints, and no namespace hints

### Requirement: Stored settings stay valid

The values that earlier versions of the plugin stored in the project's `.idea/robotcodeSettings.xml` SHALL keep their meaning, and the plugin SHALL send them to the language server.

#### Scenario: Settings stored by an earlier version

- **WHEN** a project's `robotcodeSettings.xml`, written by an earlier plugin version, holds a header style and "Filter default language" switched on
- **THEN** the Editing page shows both values, and the language server receives them

### Requirement: Analysis page

The Robot Framework settings node SHALL have an "Analysis" sub-page with these settings, and the language server SHALL use their values after the user applies them:

- diagnostic mode: "Open files only", the default, or "Workspace";
- progress mode: "Off", the default, "Simple" or "Detailed";
- find unused references, off by default;
- references code lens, off by default;
- file check interval in minutes: a whole number from 1 to 1440, 5 by default.

#### Scenario: References code lens

- **WHEN** the user switches the references code lens on and applies
- **THEN** keyword definitions in Robot Framework files show the number of references, such as "2 references", above the definition

#### Scenario: Unused references

- **WHEN** the user switches find unused references on and applies, and a suite file defines a keyword that nothing calls
- **THEN** the editor marks that keyword with the message "Keyword '<name>' is not used."

#### Scenario: Workspace diagnostic mode

- **WHEN** the diagnostic mode is "Workspace" and a Robot Framework file that is not open in an editor contains an error
- **THEN** the server reports the problems of that file, and IntelliJ marks the file as a problem file

#### Scenario: File check interval

- **WHEN** the user sets the file check interval to 2 and applies
- **THEN** the server receives `robotcode.analysis.fileCheckInterval` with the value 2 and checks the workspace files every 2 minutes

### Requirement: Cache and library settings of the Analysis page

The "Analysis" sub-page SHALL also have these settings, and the language server SHALL use their values after the user applies them:

- save location of the cache: "IDE system directory", the default, or "Project folder";
- ignored libraries, ignored variables and libraries whose arguments are ignored, all empty by default;
- global library search order, empty by default;
- load library timeout in seconds: a whole number from 1 to 3600, or empty, which is the default.

#### Scenario: Default save location

- **WHEN** the user opens the "Analysis" sub-page of a project without stored settings
- **THEN** the save location is "IDE system directory"

### Requirement: Diagnostic modifiers on the Analysis page

The "Analysis" sub-page SHALL have five lists of diagnostic codes, all empty by default: ignore, error, warning, information and hint. The language server SHALL use them after the user applies them.

#### Scenario: Ignoring a diagnostic code

- **WHEN** the user adds `KeywordNotFound` to the ignore list and applies
- **THEN** a call of a keyword that does not exist is no longer marked

### Requirement: Workspace and experimental settings on the Analysis page

The "Analysis" sub-page SHALL have the exclude patterns, by default VS Code's seven patterns `.hatch/`, `.venv/`, `node_modules/`, `.pytest_cache/`, `__pycache__/`, `.mypy_cache/` and `.robotcode_cache/`, and the experimental semantic model, off by default. The language server SHALL use their values after the user applies them.

#### Scenario: Excluding a folder

- **WHEN** the user adds `generated/` to the exclude patterns and applies
- **THEN** Find Usages of a project keyword no longer lists calls in Robot Framework files below `generated/`

#### Scenario: Removing all exclude patterns

- **WHEN** the user removes every exclude pattern, applies and reopens the project
- **THEN** the list is still empty, and the server receives an empty `robotcode.workspace.excludePatterns`

### Requirement: Values of the Analysis page

An empty load library timeout SHALL NOT be sent to the server. The "Analysis" sub-page SHALL reject a timeout outside 1 to 3600 and a file check interval outside 1 to 1440, and SHALL NOT send list entries that are blank.

#### Scenario: Empty load library timeout

- **WHEN** the load library timeout is empty
- **THEN** the settings tree contains no `loadLibraryTimeout`, and the timeout from `robot.toml` or the server's default applies

#### Scenario: Invalid load library timeout

- **WHEN** the user enters `0` as load library timeout
- **THEN** the page shows an error and the value is not stored

#### Scenario: Blank entry in a modifier list

- **WHEN** the user adds a blank entry to the ignore list and applies
- **THEN** the server receives the ignore list without the blank entry

#### Scenario: Invalid file check interval

- **WHEN** the user enters `0` as file check interval
- **THEN** the page shows an error and the value is not stored

### Requirement: Texts of the Analysis page

The texts of the "Analysis" sub-page SHALL say that the list entries are added to those in `robot.toml` (`[tool.robotcode-analyze]`, for the diagnostic modifiers `[tool.robotcode-analyze.modifiers]`), that a load library timeout replaces the one from `robot.toml`, that exclude patterns use `.gitignore` syntax, and that the save location "Project folder" is the folder `robotcode analyze` uses in the project.

#### Scenario: Text on exclude patterns

- **WHEN** the user opens the "Analysis" sub-page
- **THEN** its text says that exclude patterns use `.gitignore` syntax

### Requirement: Information and Hint diagnostics are distinguishable

The plugin SHALL show diagnostics with severity Information as weak warnings, which the Problems view lists. Diagnostics with severity Hint SHALL use the IDE's information level: the Problems view does not list them, and their message appears on hover. Error and Warning diagnostics SHALL keep their levels, and the tags for unused and deprecated code SHALL keep their effect at every level. The texts of the information and hint modifier lists SHALL describe how these levels are shown in IntelliJ.

#### Scenario: Information diagnostic

- **WHEN** a diagnostic code is in the information modifier list and the open file contains such a problem
- **THEN** the editor marks the problem as a weak warning, and the Problems view lists it

#### Scenario: Hint diagnostic

- **WHEN** a diagnostic code is in the hint modifier list and the open file contains such a problem
- **THEN** the Problems view does not list the problem, and hovering over it shows its message

### Requirement: Robocop page

The Robot Framework settings node SHALL have a "Robocop" sub-page with these settings, and the language server SHALL use their values after the user applies them:

- Robocop analysis enabled, on by default;
- config file, none by default;
- ignore Git dir, off by default;
- ignore file config, off by default.

The config file SHALL be stored and sent as entered, without a check by the plugin, as in VS Code; the language server and Robocop resolve it and report a file they cannot read.

#### Scenario: Switching Robocop off

- **WHEN** Robocop is installed in the project's interpreter and the user switches Robocop analysis off and applies
- **THEN** Robocop's diagnostics disappear, and the other RobotCode diagnostics stay

#### Scenario: Config file

- **WHEN** the user enters `robocop.toml`, a Robocop configuration file in the project folder that ignores a Robocop rule, and applies
- **THEN** the page keeps `robocop.toml`, and diagnostics of that rule disappear

#### Scenario: Missing config file

- **WHEN** the user enters the path of a file that does not exist as config file and applies
- **THEN** the value is stored as entered, and the language server reports that the Robocop configuration could not be loaded

### Requirement: Text of the Robocop page

The text of the "Robocop" sub-page SHALL say that switching Robocop analysis off removes Robocop's diagnostics but does not switch off formatting with Robocop.

#### Scenario: Text on formatting

- **WHEN** the user opens the "Robocop" sub-page
- **THEN** its text says that switching Robocop analysis off does not switch off formatting with Robocop

### Requirement: Labels of the settings pages follow VS Code

A setting on the pages of the Robot Framework settings node that VS Code also offers SHALL be labelled with the words of its VS Code setting title, the title VS Code derives from the setting key, in sentence case. Groups SHALL be named after the parts of the key that VS Code shows before the title, and the settings of one VS Code settings category SHALL be on one page.

#### Scenario: Cache setting

- **WHEN** the user opens the "Analysis" sub-page
- **THEN** the setting `robotcode.analysis.cache.ignoredLibraries` appears as "Ignored libraries" in the group "Cache"

### Requirement: Analysis settings are stored with the project

The values of the Analysis and Robocop pages SHALL be stored in the project's RobotCode settings file `.idea/robotcodeSettings.xml`, and only when they differ from their defaults. A settings file without these values SHALL yield the defaults, and the values stored before SHALL keep their meaning.

#### Scenario: Values survive a restart

- **WHEN** the user changes the diagnostic mode to "Workspace", applies and restarts the IDE
- **THEN** the Analysis page shows "Workspace", and the server receives `workspace` as diagnostic mode

#### Scenario: Settings file of an earlier version

- **WHEN** a project's `robotcodeSettings.xml` was written by an earlier plugin version
- **THEN** the Analysis and Robocop pages show the defaults, and the Editing page keeps its stored values

### Requirement: One restart per Apply

When the user changed settings on several RobotCode pages that each restart the language server on Apply, pressing OK or Apply SHALL restart the language server once, not once per page.

#### Scenario: Two pages changed

- **WHEN** the user changes a value on the Analysis page and on the Robocop page and presses OK
- **THEN** the language server restarts once, and the new server uses both values

### Requirement: General page

The Robot Framework settings node SHALL have a "General" sub-page, for VS Code's "General" category, with "Extra args", VS Code's `robotcode.extraArgs`, entered as a command line in which arguments are separated by spaces and can be quoted. The setting's text SHALL say that the arguments are not passed to the language server and to test runs.

#### Scenario: Quoted argument

- **WHEN** the user enters `--config "team settings.toml"` as robotcode extra args
- **THEN** the discovery command line contains `--config` followed by `team settings.toml` as one argument

### Requirement: Where the robotcode extra args go

The plugin SHALL pass the robotcode extra args to every `robotcode` command it runs for the project, except the language server and test runs, as global options: after the `robotcode` entry point and before the plugin's own global options, so that the plugin's options win when both set the same option. Applying a change SHALL run test discovery again and SHALL NOT restart the language server.

#### Scenario: Debug log for test discovery

- **WHEN** the user enters `--log --log-level INFO` as robotcode extra args and applies
- **THEN** test discovery runs again with `--log --log-level INFO` before `--format json` on its command line, the language server is not restarted, and neither the language server nor a test run gets these arguments

#### Scenario: Output format among the arguments

- **WHEN** the robotcode extra args contain `--format toml`
- **THEN** test discovery still reads its results, and the run markers of the tests appear

### Requirement: Language Server page

The Robot Framework settings node SHALL have a "Language Server" sub-page with "Extra args", VS Code's `robotcode.languageServer.extraArgs`, entered as a command line in which arguments are separated by spaces and can be quoted. Applying a change SHALL restart the language server. The page text SHALL say that the arguments are global `robotcode` options placed before `language-server`, and that the output they cause appears in the RobotCode entry of the Language Servers tool window.

#### Scenario: Debug log of the language server

- **WHEN** the user enters `--log --log-level INFO` as language server extra args and applies
- **THEN** the language server restarts with these arguments, its log output appears in the RobotCode entry of the Language Servers tool window, no IDE error is reported for it, and test discovery and test runs do not get these arguments

### Requirement: Extra arguments are stored per user

The robotcode extra args and the language server extra args SHALL be stored for the current user, in the project's workspace file `.idea/workspace.xml`. They SHALL NOT be written to the shared settings file `.idea/robotcodeSettings.xml`.

#### Scenario: Values survive a restart

- **WHEN** the user sets both values, applies and restarts the IDE
- **THEN** both pages show the values, and the processes get them again

#### Scenario: Shared settings file unchanged

- **WHEN** the user sets both values and applies
- **THEN** `.idea/workspace.xml` holds both values, and `.idea/robotcodeSettings.xml` contains neither

### Requirement: Settings for new projects

The Robot Framework settings pages that hold shared settings SHALL be available under File | New Projects Setup | Settings for New Projects, and the values set there SHALL be used for projects created afterwards. Pages with settings stored for the current user only, such as the extra arguments and the profile selection, SHALL NOT be offered there. Applying settings there SHALL NOT start, stop or restart a language server, and SHALL NOT run test discovery.

#### Scenario: Preset for a new project

- **WHEN** the user sets "Header style" to `*** {name}` on the Editing page under Settings for New Projects, applies, and then creates a new project
- **THEN** the Editing page of the new project shows `*** {name}`

#### Scenario: Personal settings are not offered

- **WHEN** the user opens the "Robot Framework" node under Settings for New Projects
- **THEN** it lists the Analysis, Debug, Editing, Robocop, Robot and Run pages, and not the General and Language Server pages

#### Scenario: Apply starts nothing

- **WHEN** the user changes a value under Settings for New Projects and applies
- **THEN** no `robotcode` process starts

### Requirement: Robot page

The Robot Framework settings node SHALL have a "Robot" sub-page, for VS Code's "Robot" category, with the settings Args (a command line), Paths, Python path, Languages and Variable files (lists), Env and Variables (name and value pairs), Output dir (a folder) and Mode ("Default", which passes nothing, "RPA" for `--rpa` or "Test automation" for `--norpa`). All are empty by default, and the mode is "Default".

#### Scenario: Labels as in VS Code

- **WHEN** the user opens the "Robot" sub-page
- **THEN** the settings that VS Code has appear as "Args", "Paths", "Python path", "Env", "Languages", "Variables", "Variable files", "Output dir" and "Mode", without groups

#### Scenario: Library on an extra Python path

- **WHEN** a suite imports the Python library `mylib`, which lives only in the folder `libs`, and the user adds `libs` to "Python path" and applies
- **THEN** the editor no longer reports the import as unresolved, and the library's keywords are completed

#### Scenario: Variable for analysis

- **WHEN** a suite uses `${SERVER}`, no file defines it, and the user adds the variable `SERVER` with the value `localhost` under "Variables" and applies
- **THEN** the editor no longer reports `${SERVER}` as not found

### Requirement: How the Robot settings are used

The language server SHALL receive the settings of the "Robot" page in `robotcode.robot`, under VS Code's keys, with maps from strings to strings and lists without blank entries; test discovery and runs SHALL use them as described for them. Applying a change SHALL restart the language server, and SHALL run test discovery again when the change alters the arguments that discovery passes.

#### Scenario: Language server payload

- **WHEN** `MODE=test` is set under "Env" and `SERVER=localhost` under "Variables"
- **THEN** the server receives `robotcode.robot.env` as `{"MODE": "test"}` and `robotcode.robot.variables` as `{"SERVER": "localhost"}`

#### Scenario: Output directory

- **WHEN** "Output dir" is `results/ide` and the user runs a test from the gutter, with no output directory in the run configuration
- **THEN** `output.xml`, `log.html` and `report.html` are written to `results/ide`

#### Scenario: Mode passed to discovery

- **WHEN** the user sets "Mode" to "RPA" and applies
- **THEN** test discovery runs again with `--rpa`

### Requirement: Texts of the Robot page

The texts of the "Robot" page SHALL say that lists add to those of `robot.toml`, that variables set there win over `robot.toml`, that environment variables set there win in the editor while `robot.toml`'s environment wins in runs, that paths are used only when `robot.toml` sets no paths and a run names no files or folders, and that run configurations can set their own values.

#### Scenario: Text on variables

- **WHEN** the user opens the "Robot" sub-page
- **THEN** the text of "Variables" says that variables set there win over `robot.toml`

#### Scenario: Text on paths

- **WHEN** the user opens the "Robot" sub-page
- **THEN** the text of "Paths" says that the paths are used only when `robot.toml` sets no paths and a run names no files or folders

### Requirement: Robot settings are stored with the project

The settings of the "Robot" page SHALL be stored in the project's shared settings file `.idea/robotcodeSettings.xml`, and only when they differ from their defaults. A settings file without them SHALL yield the defaults.

#### Scenario: Values survive a restart

- **WHEN** the user adds `libs` to "Python path", applies and restarts the IDE
- **THEN** the page shows `libs`, and `.idea/robotcodeSettings.xml` holds it

### Requirement: Debug page with the project defaults for runs

The Robot Framework settings node SHALL have a "Debug" sub-page with these project defaults for the runs of Robot Framework run configurations:

- "Launch wrapper", a command line; when it is empty, the wrapper of the selected `robot.toml` profile applies;
- "Output messages", off by default;
- "Output log", on by default;
- "Output timestamps", off by default;
- "Attach Python", off by default.

#### Scenario: Opening the Debug page

- **WHEN** the user opens Settings | Languages & Frameworks | Robot Framework | Debug in a project without stored RobotCode settings
- **THEN** the page shows an empty "Launch wrapper", "Output log" on, "Output messages", "Output timestamps" and "Attach Python" off, and no field for `robotcode` arguments, stop on entry or a connection timeout

#### Scenario: Searching for the wrapper

- **WHEN** the user types "wrapper" into the search field of the settings dialog
- **THEN** the Debug page is found

#### Scenario: Project default for Attach Python

- **WHEN** the user switches "Attach Python" on and applies, and starts a configuration that uses "Project default" for "Attach Python" with Debug
- **THEN** the run also starts PyCharm's Python debugger, and the language server keeps running

### Requirement: Run page with the project defaults for opening the output

The Robot Framework settings node SHALL have a "Run" sub-page with "Open output after run": "Nothing", "Report" or "Log", "Nothing" by default; and "Open output target": "Built-in preview", "Default browser" or one of the active browsers of Settings | Tools | Web Browsers and Preview, "Built-in preview" by default.

#### Scenario: Opening the Run page

- **WHEN** the user opens Settings | Languages & Frameworks | Robot Framework | Run in a project without stored RobotCode settings
- **THEN** the page shows "Open output after run" set to "Nothing" and "Open output target" set to "Built-in preview"

#### Scenario: Choosing where the output opens

- **WHEN** the user opens the "Open output target" list on the Run page
- **THEN** it lists "Built-in preview", "Default browser" and the active browsers of Settings | Tools | Web Browsers and Preview, like the "Open In | Browser" menu of an HTML file

### Requirement: Options the Run and Debug pages leave to run configurations

The "Run" and "Debug" pages SHALL NOT offer `robotcode` arguments, stop on entry or a connection timeout; these are options of a run configuration only.

#### Scenario: Options only in the run configuration

- **WHEN** the user looks for stop on entry
- **THEN** neither the "Run" nor the "Debug" page has a field for it, and the "Modify options" of a Robot Framework run configuration offer it

### Requirement: Storage of the Run and Debug defaults

The values of the "Run" and "Debug" pages SHALL be stored with the project's shared RobotCode settings. They SHALL NOT be part of the settings tree the language server receives, and applying the pages SHALL NOT restart the language server.

#### Scenario: Applying the Debug page

- **WHEN** the user changes "Launch wrapper" and applies
- **THEN** the language server keeps running, and the next run uses the new wrapper

### Requirement: Content and source roots on the Python path

The "Robot" page SHALL show, after "Python path", the switches "Add content roots to the Python path" and "Add source roots to the Python path", both on by default. With a switch on, the content roots, or the source roots including the test source roots, of a module and of the modules it depends on SHALL go on the Python path, content roots before source roots, each folder once: of the module's language server for its analysis, of its test discovery and of the runs of its configurations.

#### Scenario: Library in a source root

- **WHEN** a suite imports the Python library `mylib`, which lives only in the folder `src`, `src` is marked as Sources, and both switches have their defaults
- **THEN** the editor does not report the import as unresolved, and the library's keywords are completed

#### Scenario: Resource in a test source root

- **WHEN** a suite imports `common.resource`, which lives only in the folder `tests/resources`, and that folder is marked as Test Sources
- **THEN** the editor does not report the import as unresolved

#### Scenario: Switch turned off

- **WHEN** `src` is marked as Sources, the user turns off "Add source roots to the Python path" and applies
- **THEN** the editor reports the import of `mylib` from `src` as unresolved again

#### Scenario: Module that the RobotCode module depends on

- **WHEN** a suite belongs to a module that depends on the module `shared`, whose source root holds the library `sharedlib`, and another module that it doesn't depend on holds the library `otherlib` in its source root
- **THEN** the import of `sharedlib` resolves in the suite, and the import of `otherlib` is reported as unresolved

#### Scenario: Order of the entries

- **WHEN** "Python path" is `libs`, and the module has the content root `/p` and the source root `/p/src`, with both switches on
- **THEN** the Python path holds `libs`, `/p` and `/p/src` in this order

#### Scenario: Text of the switches

- **WHEN** the user opens the "Robot" sub-page
- **THEN** the text of the switches says that they put the roots of a module, and of the modules it depends on, on the Python path of that module's analysis, test discovery and runs, like PyCharm's Python run configurations

#### Scenario: Stored only when changed

- **WHEN** both switches keep their defaults
- **THEN** `.idea/robotcodeSettings.xml` holds no entry for them, and after the user turns one off, applies and restarts the IDE, it is still off

#### Scenario: Roots of two modules

- **WHEN** the modules `a` and `b` have the source roots `a/src` and `b/src`, neither depends on the other, and both switches have their defaults
- **THEN** a suite of `a` resolves the libraries of `a/src` and reports those of `b/src` as unresolved, and a suite of `b` the other way round

### Requirement: Where the roots are used

The roots SHALL be used wherever the entries of "Python path" are used, after them: in the language server's settings and initialization options, by test discovery, and by every run, before the Python path of the run configuration. The PyCharm options "Add content roots to PYTHONPATH" and "Add source roots to PYTHONPATH" of a Robot Framework run configuration SHALL stay independent of the switches and keep their defaults.

#### Scenario: Language server settings

- **WHEN** "Python path" is `libs`, and the module has the content root `/p` and the source root `/p/src`, with both switches on
- **THEN** the language server receives `robotcode.robot.pythonPath` as `["libs", "/p", "/p/src"]`

#### Scenario: Roots in a run

- **WHEN** a run configuration with the Python path `more_libs` runs, "Python path" on the "Robot" page is `libs`, and the module has the content root `/p` and the source root `/p/src`
- **THEN** the run passes `-P libs -P /p -P /p/src -P more_libs`

#### Scenario: PyCharm's options of a new run configuration

- **WHEN** the user runs a test from the gutter in a project with both switches on
- **THEN** the new run configuration's options "Add content roots to PYTHONPATH" and "Add source roots to PYTHONPATH" are off, and `PYTHONPATH` gets no entry from the project's roots

### Requirement: Root changes take effect while the project is open

When the content roots, the source roots or the module dependencies change while the project is open and this changes the Python path, the language server SHALL restart and test discovery SHALL run again, as after applying a change of "Python path". A change that leaves the Python path as it was SHALL restart nothing.

#### Scenario: Folder marked as Sources

- **WHEN** the user marks the folder `src`, which holds `mylib`, as Sources Root in the Project view while a suite that imports `mylib` is open
- **THEN** the language server restarts, test discovery runs again, and the editor no longer reports the import as unresolved, without a restart of the IDE

#### Scenario: Change that leaves the Python path as it was

- **WHEN** the user marks a folder as Excluded, which changes no content root and no source root
- **THEN** the language server does not restart, and test discovery does not run again

### Requirement: Show whats new on update on the General page

The General page SHALL show the checkbox "Show whats new on update", for VS Code's `robotcode.showWhatsNewOnUpdate`, on by default. Its text SHALL say that it shows a notification with a link to the news when RobotCode was updated, and that it applies to all projects of the IDE.

#### Scenario: Default

- **WHEN** the user opens the General page in an IDE in which the setting was never changed
- **THEN** "Show whats new on update" is checked

#### Scenario: Text of the setting

- **WHEN** the user opens the General page
- **THEN** the text of "Show whats new on update" says that it shows a notification with a link to the news after an update, and that it applies to all projects

### Requirement: Show whats new on update is stored for the IDE

"Show whats new on update" SHALL apply to all projects of the IDE and SHALL be stored in the IDE's configuration, only when it differs from its default. It SHALL NOT be written to `.idea/robotcodeSettings.xml` or `.idea/workspace.xml`.

#### Scenario: Turned off in one project

- **WHEN** the user turns off "Show whats new on update" on the General page of one project and applies
- **THEN** the General page of another project shows it turned off, and neither project's `.idea/robotcodeSettings.xml` nor `.idea/workspace.xml` holds it

#### Scenario: Value survives a restart

- **WHEN** the user turns the setting off, applies and restarts the IDE
- **THEN** the General page shows it turned off

### Requirement: Mode on the Language Server page

The Language Server page SHALL also have "Mode", VS Code's `robotcode.languageServer.mode`, with the values "Automatic", the default, "stdio", "socket" and "tcp". Its text SHALL say that "Automatic" connects through a socket with a local interpreter and through TCP with a WSL interpreter, and that "stdio" needs no network, for WSL setups whose localhost forwarding is off. Applying a changed mode SHALL restart the language servers.

#### Scenario: Page of a new project

- **WHEN** the user opens the Language Server page of a project for the first time
- **THEN** "Mode" shows "Automatic" above "Extra args", and its text explains "Automatic" and "stdio"

#### Scenario: Mode changed

- **WHEN** the user sets "Mode" to "stdio" and applies
- **THEN** the language servers restart in stdio mode

### Requirement: The language server mode is stored per user

"Mode" SHALL be stored for the current user, in the project's workspace file `.idea/workspace.xml`, like the extra arguments, and SHALL NOT be written to the shared settings file `.idea/robotcodeSettings.xml`.

#### Scenario: Mode survives a restart

- **WHEN** the user sets "Mode" to "stdio", applies and restarts the IDE
- **THEN** the page shows "stdio", `.idea/workspace.xml` holds it, `.idea/robotcodeSettings.xml` does not, and the language servers start in stdio mode

### Requirement: Python evaluation on the Analysis page

The "Analysis" sub-page SHALL have a choice for the capability Python evaluation, next to the load library timeout: "From robot.toml", the default, "Allow" or "Deny". The language server SHALL use it after the user applies it.

#### Scenario: Python evaluation from robot.toml

- **WHEN** the choice for Python evaluation is "From robot.toml"
- **THEN** the settings tree contains no `python-evaluation` in `robotcode.analysis.capabilities`, and the entry from `robot.toml` or the default, deny, applies

#### Scenario: Python evaluation allowed

- **WHEN** the user chooses "Allow" for Python evaluation and applies
- **THEN** the settings tree contains `python-evaluation` with `"allow"` in `robotcode.analysis.capabilities`
