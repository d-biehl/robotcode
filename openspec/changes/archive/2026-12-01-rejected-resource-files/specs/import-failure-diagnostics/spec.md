## ADDED Requirements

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
