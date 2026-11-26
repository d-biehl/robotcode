## MODIFIED Requirements

### Requirement: Content and source roots on the Python path

The "Robot" page SHALL show, after "Python path", the switches "Add content roots to the Python path" and "Add source roots to the Python path", both on by default. With a switch on, the content roots, or the source roots including the test source roots, of a module and of the modules it depends on SHALL go on the Python path, content roots before source roots, each folder once: of the module's language server for its analysis, and of the module whose Python interpreter RobotCode uses for test discovery and runs.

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
- **THEN** the text of the switches says that they put the roots of a module, and of the modules it depends on, on the Python path of the analysis of that module's files, and the roots of the module whose interpreter RobotCode uses on the Python path of test discovery and runs, like PyCharm's Python run configurations

#### Scenario: Stored only when changed

- **WHEN** both switches keep their defaults
- **THEN** `.idea/robotcodeSettings.xml` holds no entry for them, and after the user turns one off, applies and restarts the IDE, it is still off

#### Scenario: Roots of two modules

- **WHEN** the modules `a` and `b` have the source roots `a/src` and `b/src`, neither depends on the other, and both switches have their defaults
- **THEN** a suite of `a` resolves the libraries of `a/src` and reports those of `b/src` as unresolved, and a suite of `b` the other way round
