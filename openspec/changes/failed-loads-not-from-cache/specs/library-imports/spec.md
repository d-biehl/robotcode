## ADDED Requirements

### Requirement: A failed load is loaded again in the next session

When loading a library or variable file reported errors, RobotCode SHALL NOT take that result from its disk cache in a later session, such as after a restart of the language server or in the next `robotcode analyze code` run, but load the library or variable file again, also when its file is unchanged. Within one session the result SHALL be kept as before.

#### Scenario: Variable file whose missing file was created
- **WHEN** `Variables    ./mode_vars.py` reported an error because `get_variables` reads `mode.txt` next to it, which didn't exist, and `mode.txt` is then created without `mode_vars.py` changing
- **THEN** the next `robotcode analyze code` run loads `mode_vars.py` again and reports no error for the import and no `VariableNotFound` for `${MODE}`

#### Scenario: Variable file whose missing module was installed
- **WHEN** `Variables    ./vars.py` reported an error because `vars.py` imports a module that is not installed, and the module is then installed
- **THEN** the next session loads `vars.py` again and reports no error for the import

#### Scenario: Library whose missing file was created
- **WHEN** `Library    ./ConfigLib.py` reported an error because its `__init__` reads `config.txt` next to it, which didn't exist, and `config.txt` is then created without `ConfigLib.py` changing
- **THEN** the next `robotcode analyze code` run loads `ConfigLib.py` again and reports no error for the import

#### Scenario: Load without errors
- **WHEN** a variable file or library loaded without errors and its file is unchanged
- **THEN** the next session takes it from the disk cache without loading it again
