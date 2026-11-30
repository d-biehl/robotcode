# Spec: library-imports

## Purpose

Defines how RobotCode loads library and variable file imports for the analysis: the time limit and what happens when it expires, how a timed-out load is kept, how an import that ends early is reported, how loaded documentation is cached per set of import arguments, and how a load without the import's arguments is made visible.

## Requirements

### Requirement: Loading stops when the load timeout expires

RobotCode SHALL end the process that loads a library or variable file for the analysis when the configured load timeout expires (`load-library-timeout`, default 10 seconds). The load SHALL return a timeout error right after the timeout, without waiting for the library or variable file to finish, and no code of the library or variable file SHALL keep running in that process afterwards. A load that finishes within the timeout SHALL behave as before.

#### Scenario: Library that blocks at import
- **WHEN** a suite imports a library whose module blocks for 60 seconds at import and `load-library-timeout` is 2
- **THEN** the import reports that loading the library timed out after 2 seconds
- **AND** the analysis of the suite finishes without waiting for the 60 seconds

#### Scenario: Library code does not continue
- **WHEN** a library that would write a file after blocking at import for 5 seconds is loaded with a timeout of 1 second
- **THEN** the file is not written, also not after the 5 seconds

#### Scenario: Variable file that blocks
- **WHEN** a suite has `Variables    slow_vars.py` whose module blocks for 60 seconds and `load-library-timeout` is 2
- **THEN** the import reports that loading timed out after 2 seconds, without waiting for the 60 seconds

#### Scenario: Default library that blocks
- **WHEN** loading `BuiltIn`, which every file imports by default, times out
- **THEN** the file reports "Can't import default library 'BuiltIn': …" with the timeout message, as before

#### Scenario: Library that loads in time
- **WHEN** a library loads within the timeout
- **THEN** its keywords and documentation are available as before

### Requirement: A library that exits at import is reported on the import

When a library or variable file ends the process that loads it, for example with `sys.exit()` at import, RobotCode SHALL report on the import that loading failed because the import ended with that exit code before it finished, without mentioning the process that RobotCode loads it in, with the code `LibraryExitError` for a library and `VariablesExitError` for a variable file, and SHALL continue the analysis. The result SHALL be kept like a timed-out load. The analysing process SHALL NOT end.

#### Scenario: Library calls sys.exit at import
- **WHEN** a suite imports a library whose module calls `sys.exit(0)` at import and calls `Not Existing Keyword`
- **THEN** the import reports `LibraryExitError`: loading the library failed because the import ended with exit code 0 before it finished
- **AND** `robotcode analyze code` also reports `KeywordNotFound` for `Not Existing Keyword`

### Requirement: A timed-out load is kept until the library changes

A load that timed out SHALL be kept as the result of that import in the same way as the result of a load that failed with an error, which RobotCode keeps while an analysed file imports the library or variable file: other files and later analyses in the same session (a language server run, or one `robotcode analyze code` run) that import the same library or variable file with arguments that resolve to the same values SHALL get that result without a new load.

#### Scenario: Two suites import the same blocking library
- **WHEN** two suites import the same library with the same arguments in one `robotcode analyze code` run and loading it times out
- **THEN** the library is loaded once
- **AND** both imports report the timeout

#### Scenario: The library file changes
- **WHEN** loading a library timed out in the language server and the library's source file is then saved
- **THEN** the library is loaded again for the next analysis

#### Scenario: A new session
- **WHEN** a library timed out in one `robotcode analyze code` run and loads within the timeout in the next run
- **THEN** the next run shows its keywords and no timeout

#### Scenario: Not in the namespace cache
- **WHEN** namespace caching is enabled and a suite has `Library    SlowLib.py    slow`, whose load times out, followed by `Library    SlowLib.py    fast    AS    Fast`, which loads
- **THEN** the analysis of the suite is not written to the namespace cache

### Requirement: A load without the import's arguments is reported

For an import in the analysed file whose library RobotCode loads without arguments because loading it with the import's arguments failed, RobotCode SHALL report, in addition to the original error, an information diagnostic `LibraryLoadedWithoutArguments` on the import, saying that the keywords shown come from loading the library without arguments because loading it with the import's arguments failed.

#### Scenario: Initializing the library fails
- **WHEN** a suite has `Library    StrictLib.py    bogus` and `StrictLib.__init__` raises `ValueError` for `bogus`
- **THEN** the import reports the initialization error as before
- **AND** it reports the information diagnostic `LibraryLoadedWithoutArguments`
- **AND** the keywords of `StrictLib` are found in the suite

#### Scenario: Too many arguments
- **WHEN** a suite has `Library    StrictLib.py    a    b    c` and `StrictLib` accepts at most one argument
- **THEN** the import reports Robot Framework's argument error and the information diagnostic `LibraryLoadedWithoutArguments`

#### Scenario: Variable that cannot be resolved
- **WHEN** a suite has `Library    StrictLib.py    ${NOT_KNOWN}` and `${NOT_KNOWN}` is not defined anywhere RobotCode can see
- **THEN** the import reports that the variable was not found and the information diagnostic `LibraryLoadedWithoutArguments`

#### Scenario: The load without arguments fails too
- **WHEN** a library requires an argument and its import's argument cannot be used
- **THEN** only the original error is reported, without `LibraryLoadedWithoutArguments`

#### Scenario: Arguments ignored on purpose
- **WHEN** a library matches `ignore-arguments-for-library` and its import has arguments
- **THEN** no `LibraryLoadedWithoutArguments` diagnostic is reported

### Requirement: Each set of import arguments has its own stored documentation

RobotCode SHALL keep the documentation of a library or variable file in its disk cache per set of import arguments, resolved with the variables RobotCode knows for the import. An import whose arguments differ from those of a stored entry SHALL be loaded with its own arguments, and its errors SHALL be reported, also when documentation of the same library or variable file with other arguments is stored and also after a restart, without clearing the cache.

#### Scenario: Argument added to a library without arguments
- **WHEN** `Library    NoArgumentLib.py` was analysed and stored in the disk cache and the import is changed to `Library    NoArgumentLib.py    extra`
- **THEN** the import reports Robot Framework's error that the library expects no arguments, without clearing the cache

#### Scenario: Mistyped Remote URL
- **WHEN** `Library    Remote    http://127.0.0.1:8270` loaded and was stored, and the URL is changed to one that refuses the connection
- **THEN** the import reports the connection error, and the keywords loaded from the first URL are not used for it

#### Scenario: Argument sets stay cached
- **WHEN** one suite imports `ModeLib` with `a` and another with `b`, and the keywords of `ModeLib` depend on that argument
- **THEN** each import gets the keywords of its own argument, also in the next session, where both come from the disk cache without a new load

#### Scenario: Arguments ignored on purpose keep one entry
- **WHEN** a library matches `ignore-arguments-for-library` and is imported with arguments
- **THEN** it is loaded without arguments and stored under one entry without the arguments

### Requirement: A timed-out load is reported

The import SHALL report that loading timed out after the configured number of seconds, with the code `LibraryTimeoutError` for a library and `VariablesTimeoutError` for a variable file (for a library that Robot Framework imports by default, such as `BuiltIn`, the analysed file reports it), in the language server and in `robotcode analyze code`.

#### Scenario: Code of a timed-out variable file
- **WHEN** a suite has `Variables    slow_vars.py` whose module blocks for 60 seconds and `load-library-timeout` is 2
- **THEN** the import is reported with the code `VariablesTimeoutError`

### Requirement: When a timed-out load is repeated

A library SHALL be loaded again when a file in the directory of its source changes (for a package: in its package directory; for a library RobotCode cannot find without loading it: on the Python path), a variable file when the file itself changes (only when RobotCode knows its path without loading it), and both in a new session, for example after the language server restarts because the configuration changed or because of Clear Cache and Restart.

#### Scenario: The variable file changes
- **WHEN** loading a variable file imported by its path timed out in the language server and the variable file is then saved
- **THEN** the variable file is loaded again for the next analysis

### Requirement: Timed-out results are not cached

A timed-out result SHALL NOT be written to the disk cache, and the analysis of files that depend on it SHALL NOT be written to the namespace cache.

#### Scenario: Disk cache after a timeout
- **WHEN** loading a library times out
- **THEN** no entry for that load is written to the disk cache

### Requirement: A library whose import arguments fail is loaded without them

When RobotCode loads a library with the arguments of its import and that load fails, because the arguments cannot be resolved or do not match the library's arguments or because initializing the library fails, RobotCode SHALL still load the library without arguments and use the keywords of that load, as before.

#### Scenario: Keywords after too many arguments
- **WHEN** a suite has `Library    StrictLib.py    a    b    c` and `StrictLib` accepts at most one argument
- **THEN** the keywords of `StrictLib` are found in the suite

### Requirement: When no LibraryLoadedWithoutArguments is reported

The diagnostic `LibraryLoadedWithoutArguments` SHALL NOT be reported when the load without arguments fails too, when the import has no arguments, or when RobotCode does not load the library with the import's arguments at all, for example because `ignore-arguments-for-library` makes it load the library without arguments on purpose.

#### Scenario: Import without arguments that fails
- **WHEN** a library is imported without arguments and loading it fails
- **THEN** no `LibraryLoadedWithoutArguments` diagnostic is reported

### Requirement: Stored entries per argument set

Each argument set that loads without errors SHALL be served from the disk cache in later sessions. A library that matches `ignore-arguments-for-library` is loaded without arguments and SHALL have one stored entry.

#### Scenario: Next session
- **WHEN** a library imported with the argument `a` loaded without errors in one session
- **THEN** the next session gets its documentation for `a` from the disk cache without a new load

### Requirement: A library import loads the class Robot Framework loads

For a library import, RobotCode SHALL load the same class or module that the installed Robot Framework loads for it, by name and by path. On Robot Framework ≥ 7.2 this includes a library class whose name differs from its module when it is the only class of that module marked with `ROBOT_AUTO_KEYWORDS`, by `@library` or by hand. The keywords of that class SHALL be available like those of any library class.

#### Scenario: Class with another name than its module
- **WHEN** on Robot Framework ≥ 7.2 the module `mylib/keywords.py` defines only the class `MyLibKeywords` with `ROBOT_AUTO_KEYWORDS = True` and the method `do_greeting`, and a suite has `Library    mylib.keywords` and calls `Do Greeting    World`
- **THEN** `robotcode analyze code` reports neither `LibraryContainsNoKeywords` on the import nor `KeywordNotFound` for `Do Greeting`
- **AND** the location of `Do Greeting` is the line of `def do_greeting` in `mylib/keywords.py`

#### Scenario: Class marked with @library, imported by path
- **WHEN** on Robot Framework ≥ 7.2 the file `deco_lib.py` defines only the class `Other` decorated with `@library` and its method `greet` decorated with `@keyword`, and a suite has `Library    deco_lib.py`
- **THEN** the import provides the keyword `Greet`

#### Scenario: More than one marked class
- **WHEN** on Robot Framework ≥ 7.2 a module defines two classes with `ROBOT_AUTO_KEYWORDS`, neither named like the module, and no module-level keywords
- **THEN** the import reports `LibraryContainsNoKeywords`, as `robot` loads the module as well

#### Scenario: Robot Framework older than 7.2
- **WHEN** on Robot Framework < 7.2 a suite imports the module `mylib.keywords` from the first scenario
- **THEN** the import reports `LibraryContainsNoKeywords`, as `robot` loads the module as well

### Requirement: A failed library import is named as in Robot Framework

When importing a library fails, RobotCode SHALL report it with the same wording as `robot`: "Importing library '<name>' failed: …", in the analysis and in `robotcode doc`.

#### Scenario: Library that does not exist
- **WHEN** a suite has `Library    NoSuchLib` and no module `NoSuchLib` exists
- **THEN** `robotcode analyze code` reports "Importing library 'NoSuchLib' failed: ModuleNotFoundError: No module named 'NoSuchLib'" on the import

#### Scenario: Documentation of a library that does not exist
- **WHEN** `robotcode doc lib NoSuchLib` runs and no module `NoSuchLib` exists
- **THEN** the error output contains "Importing library 'NoSuchLib' failed"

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
