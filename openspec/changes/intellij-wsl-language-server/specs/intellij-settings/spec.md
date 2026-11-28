# Spec Delta

## ADDED Requirements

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
