## ADDED Requirements

### Requirement: The folder of the sessions from the environment

When `ROBOTCODE_SESSIONS_DIR` is set to a value that is not empty, every `robotcode session` command SHALL use that folder as the folder of the sessions instead of the one platformdirs picks. It SHALL create the folder when it is missing, open only to the user on Linux and macOS, and SHALL NOT change the permissions of a folder that exists.

#### Scenario: A folder set in the environment
- **WHEN** `ROBOTCODE_SESSIONS_DIR` names a folder and `robotcode session start repl` runs
- **THEN** the file of the session is in that folder
- **AND** `robotcode session list` with the same variable lists the session

#### Scenario: A command without the variable
- **WHEN** a session runs in a folder set by `ROBOTCODE_SESSIONS_DIR` and `robotcode session list` runs without the variable
- **THEN** it doesn't list that session

#### Scenario: A missing folder
- **WHEN** `ROBOTCODE_SESSIONS_DIR` names a folder that doesn't exist and `robotcode session start repl` runs on Linux
- **THEN** the folder is created with permissions only for the user

#### Scenario: A folder that exists
- **WHEN** `ROBOTCODE_SESSIONS_DIR` names a folder that exists with the mode `0755` and `robotcode session start repl` runs on Linux
- **THEN** the folder keeps that mode, and only the user can read the file of the session

#### Scenario: An empty value
- **WHEN** `ROBOTCODE_SESSIONS_DIR` is set to an empty value
- **THEN** the `session` commands use the folder that platformdirs picks

#### Scenario: A path too long for the channel
- **WHEN** `ROBOTCODE_SESSIONS_DIR` names a folder on Linux whose path leaves no room for the name of the session's Unix socket, and `robotcode session start repl` runs
- **THEN** `start` prints the address of the channel and the reason, without a traceback, and exits with code 252

### Requirement: The variable in the guide on sessions

The guide on sessions SHALL name `ROBOTCODE_SESSIONS_DIR` where it says where a session keeps its files, and SHALL say that only processes with the same value see the sessions in that folder.

#### Scenario: Moving the folder of the sessions
- **WHEN** a reader looks up how to keep the files of the sessions in another folder
- **THEN** the guide names `ROBOTCODE_SESSIONS_DIR` and says that a `session` command without the same value doesn't find those sessions
