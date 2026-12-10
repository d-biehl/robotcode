## ADDED Requirements

### Requirement: Init files are named `__init__` plus an active extension

A served Markdown file whose name is `__init__.` followed by an active extension, case ignored, SHALL be an init file, as the Robot Framework User Guide names initialization files. This SHALL hold also for `__init__.robot.md`, which Robot Framework itself ignores (robotframework#5853). Every other served Markdown file SHALL be a suite file.

#### Scenario: Init file with the extension md
- **WHEN** the extension `md` is active and a folder contains `__init__.md`
- **THEN** RobotCode analyses it with the rules of an init file

#### Scenario: Init file with the extension robot.md
- **WHEN** the extension `robot.md` is active and a folder contains `__init__.robot.md`
- **THEN** RobotCode analyses it with the rules of an init file

#### Scenario: Suite file
- **WHEN** the extension `robot.md` is active and a folder contains `shop.robot.md`
- **THEN** RobotCode analyses it as a suite file

## REMOVED Requirements

### Requirement: File names follow Robot Framework

**Reason**: It made `__init__.robot.md` a suite file because Robot Framework does not read it as an init file. Robot Framework does not read it as a suite file either: it skips the file, a bug (robotframework#5853). RobotCode follows the naming rule of the User Guide instead.

**Migration**: None. `__init__.md` stays an init file; `__init__.robot.md` is now one too, see "Init files are named `__init__` plus an active extension".
