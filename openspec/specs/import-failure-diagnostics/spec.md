# import-failure-diagnostics Specification

## Purpose

Defines the codes of the diagnostics RobotCode reports for `Library`, `Resource` and `Variables` imports that fail, so that tools, diagnostics modifiers and `--code` filters can tell a missing file or module apart from other import failures without reading the message.

## Requirements

### Requirement: An import whose file or module is not found

A `Library`, `Resource` or `Variables` import whose file does not exist, whose module can't be found when it is imported by name, or whose name ends in a class or module that the module before the last dot doesn't contain, SHALL be reported at the import with the code `LibraryNotFound`, `ResourceNotFound` or `VariablesNotFound`, with the severity error and the message as before.

#### Scenario: Library that is not installed
- **WHEN** a suite has `Library    NoSuchLibrary` and no module of that name can be imported
- **THEN** the import is reported with the code `LibraryNotFound` and a message that starts with `Importing library 'NoSuchLibrary' failed: ModuleNotFoundError`

#### Scenario: Class that the module doesn't contain
- **WHEN** a suite has `Library    mymod.MyLibary` and the module `mymod` on the Python path contains only the class `MyLibrary`
- **THEN** the import is reported with the code `LibraryNotFound` and the message `Importing library 'mymod.MyLibary' failed: Module 'mymod' does not contain 'MyLibary'.`, not with `ImportContainsErrors`

#### Scenario: Name below a module that is not a package
- **WHEN** a suite has `Library    flatmod.sub.Thing` and `Variables    flatmod.sub.Thing`, and `flatmod` on the Python path is a module, not a package
- **THEN** the imports are reported with the codes `LibraryNotFound` and `VariablesNotFound`, not with `ImportContainsErrors`

#### Scenario: Variable file imported by a module name that doesn't exist
- **WHEN** a suite has `Variables    no_such_variables_module` and no module of that name can be imported
- **THEN** the import is reported with the code `VariablesNotFound`

#### Scenario: Path with a variable
- **WHEN** a suite has `Library    ${CURDIR}/lib/NoFile.py` and `Variables    ${CURDIR}/vars/missing.py`, and neither file exists
- **THEN** the imports are reported with the codes `LibraryNotFound` and `VariablesNotFound`

#### Scenario: Library file that does not exist
- **WHEN** a suite has `Library    ./lib/NoFile.py` and the file does not exist
- **THEN** the import is reported with the code `LibraryNotFound` and the message `Test library './lib/NoFile.py' does not exist.`

#### Scenario: Resource file that does not exist
- **WHEN** a suite has `Resource    ./res/missing.resource` and the file does not exist
- **THEN** the import is reported with the code `ResourceNotFound` and the message `Resource file './res/missing.resource' does not exist.`

#### Scenario: Variable file that does not exist
- **WHEN** a suite has `Variables    ./vars/missing.py` and the file does not exist
- **THEN** the import is reported with the code `VariablesNotFound` and the message `Variable file './vars/missing.py' does not exist.`

### Requirement: Other failures of an import

Any other failure of a `Library`, `Resource` or `Variables` import that is not an error inside the imported file SHALL be reported at the import with the code `LibraryImportFailed`, `ResourceImportFailed` or `VariablesImportFailed`, with the severity error and the message as before.

#### Scenario: Wrong library arguments
- **WHEN** a suite has `Library    ./lib/ArgLib.py    1` and the class `ArgLib` takes no arguments
- **THEN** the import is reported with the code `LibraryImportFailed` and the message `Library 'ArgLib' expected 0 arguments, got 1.`, and the information `LibraryLoadedWithoutArguments` is reported as before

#### Scenario: Wrong arguments for a library imported by name
- **WHEN** a suite has `Library    ArgLib    1`, `ArgLib.py` is on the Python path and the class `ArgLib` takes no arguments
- **THEN** the import is reported with the code `LibraryImportFailed`, as for the import by path

#### Scenario: `__init__` that raises Robot Framework's DataError
- **WHEN** a suite has `Library    InitDataErrorLib` and `Library    ./lib/InitDataErrorLib.py`, and the `__init__` of the class raises `robot.errors.DataError("config missing")`
- **THEN** both imports are reported with the code `LibraryImportFailed` and a message that ends with `failed: config missing`

#### Scenario: Variable in the import name that can't be resolved
- **WHEN** a suite has `Resource    ${NOPE}/x.resource` and `${NOPE}` is not defined
- **THEN** the import is reported with the code `ResourceImportFailed` and the message `Replacing variables from setting 'Resource' failed: Variable '${NOPE}' not found.`, and `${NOPE}` is reported with `VariableNotFound` as before

#### Scenario: Resource file with an invalid extension
- **WHEN** a suite has `Resource    ./res/notres.py` and the file exists
- **THEN** the import is reported with the code `ResourceImportFailed` and a message that starts with `Invalid resource file extension '.py'.`

#### Scenario: Variable file with a name that can't be resolved
- **WHEN** a suite has `Variables    ${NOPE}/v.py` and `${NOPE}` is not defined
- **THEN** the import is reported with the code `VariablesImportFailed`

### Requirement: Errors inside the imported file keep their code

An error inside the imported library or variable file SHALL still be reported with `ImportContainsErrors`, and RobotCode's own codes for imports, such as `LibraryTimeoutError`, `LibraryExitError` or `ImportRequiresValue`, SHALL stay as they are.

#### Scenario: Library with a missing dependency
- **WHEN** a suite imports `./lib/DepMissingLib.py`, which exists and imports a module that is not installed
- **THEN** the import is reported with the code `ImportContainsErrors`

#### Scenario: Library that raises while it is imported
- **WHEN** a suite imports `./lib/RaisingLib.py`, which raises `RuntimeError` at import
- **THEN** the import is reported with the code `ImportContainsErrors`

#### Scenario: Library that raises AttributeError while it is imported
- **WHEN** a suite imports `./lib/AttrErrLib.py`, which runs `None.foo` at import
- **THEN** the import is reported with the code `ImportContainsErrors`

#### Scenario: `__init__` that raises an exception
- **WHEN** a suite imports `./lib/InitFailLib.py`, whose class raises `ValueError` in `__init__`
- **THEN** the import is reported with the code `ImportContainsErrors`

### Requirement: A variable file of the configuration that doesn't exist

A variable file given in the configuration, such as `variable-files` in `robot.toml`, that doesn't exist SHALL be reported with the code `VariablesNotFound`, with the severity error and the message as before.

#### Scenario: Missing variable file in robot.toml
- **WHEN** `robot.toml` has `variable-files = ["missing_vars.py"]` and the file doesn't exist
- **THEN** the analysis reports the code `VariablesNotFound` and a message that ends with `Variable file 'missing_vars.py' does not exist.`

### Requirement: The same codes everywhere

The codes of failed imports SHALL be the same in the language server and in `robotcode analyze code`, whether the semantic-model analysis path is enabled or not, and on every supported Robot Framework version. They SHALL work with the diagnostics modifiers like any other code.

#### Scenario: Semantic model on and off
- **WHEN** a suite with `Resource    ./res/missing.resource` is analyzed once with `robotcode.experimental.semanticModel` off and once with it on
- **THEN** both report the import with the code `ResourceNotFound`

#### Scenario: Suppressed
- **WHEN** the line `Resource    ./res/missing.resource` carries `# robotcode: ignore[ResourceNotFound]`
- **THEN** the import is not reported

### Requirement: A resource file that Robot Framework refuses to import

A `Resource` import of a file that Robot Framework refuses to import because of a section SHALL be reported at the import with the code `ResourceImportFailed`, the severity error and Robot Framework's message, and the file's keywords, variables and imports SHALL NOT be available to the importing file. Robot Framework refuses a `*** Test Cases ***` or `*** Tasks ***` section on every supported version, and any unrecognised section header from Robot Framework 6.1 on.

#### Scenario: Resource file with a Tasks section and keywords
- **WHEN** a suite has `Resource    withtasks.robot` and calls `Task Keyword`, and `withtasks.robot` has a `*** Tasks ***` section on line 1 and a `*** Keywords ***` section that defines `Task Keyword`
- **THEN** the import is reported with the code `ResourceImportFailed` and a message that ends with `on line 1: Resource file with 'Tasks' section is invalid.`, and the call of `Task Keyword` is reported with `KeywordNotFound`

#### Scenario: Resource file with only test cases
- **WHEN** a suite has `Resource    onlytests.robot`, and `onlytests.robot` has only a `*** Test Cases ***` section
- **THEN** the import is reported with the code `ResourceImportFailed` and a message that ends with `Resource file with 'Test Cases' section is invalid.`, and not with `ResourceEmpty`

#### Scenario: Unrecognised section header from Robot Framework 6.1 on
- **WHEN** on Robot Framework 6.1 or newer a suite has `Resource    unknownheader.resource` and calls `Foo Keyword`, and `unknownheader.resource` starts with `*** Foo ***` and defines `Foo Keyword` in a `*** Keywords ***` section
- **THEN** the import is reported with the code `ResourceImportFailed` and a message that contains `Unrecognized section header '*** Foo ***'`, and the call of `Foo Keyword` is reported with `KeywordNotFound`

#### Scenario: Unrecognised section header before Robot Framework 6.1
- **WHEN** the same suite is analysed on Robot Framework 5.0 or 6.0
- **THEN** the import is not reported and `Foo Keyword` is found, as Robot Framework imports the file there

#### Scenario: The resource file itself
- **WHEN** `unknownheader.resource` is analysed itself
- **THEN** it gets no diagnostic with Robot Framework's import message (`Error in file …`) and none with the code `ResourceImportFailed`; its own diagnostics are not changed by this requirement

#### Scenario: Resource file analysed as a suite first
- **WHEN** `withtasks.robot` was analysed as a suite before a suite with `Resource    withtasks.robot` is analysed
- **THEN** the import is reported with the code `ResourceImportFailed`, as when it is analysed first

#### Scenario: Resource file fixed
- **WHEN** a suite reported `Resource    withtasks.robot` with `ResourceImportFailed`, and the `*** Tasks ***` section is then removed from `withtasks.robot`
- **THEN** the suite is analysed again and reports neither `ResourceImportFailed` for the import nor `KeywordNotFound` for `Task Keyword`

#### Scenario: Imported through another resource file
- **WHEN** a suite has `Resource    mid.resource`, and `mid.resource` imports `withtasks.robot`
- **THEN** the suite's import of `mid.resource` is reported with the code `ImportContainsErrors`

#### Scenario: Going to the refused file
- **WHEN** the user goes to the definition of `withtasks.robot` in `Resource    withtasks.robot`, or hovers over it
- **THEN** it leads to and describes `withtasks.robot`, as for an import that works

#### Scenario: Refused resource file that imports itself
- **WHEN** `cycle.resource` has a `*** Test Cases ***` section and imports `helpers.resource`, which imports `cycle.resource`, and `cycle.resource` is analysed itself
- **THEN** its import of `helpers.resource` is not reported with `ImportContainsErrors`
