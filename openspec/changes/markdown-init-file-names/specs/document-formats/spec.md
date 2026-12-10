## MODIFIED Requirements

### Requirement: parse-include patterns limit the served Markdown files

When `parse-include` sets patterns, RobotCode SHALL serve a Markdown file only when it also matches one of them as Robot Framework matches them, with relative patterns taken from the project root, unless it is an init file: its name is `__init__.` followed by an active extension, case ignored.

#### Scenario: parse-include pattern
- **WHEN** the robot.toml contains `parse-include = ["docs/*.md"]`, on Robot Framework 7.5.1
- **THEN** RobotCode serves `docs/guide.md` and serves neither `README.md` nor `tests/shop.robot.md`, which Robot Framework does not parse either

#### Scenario: Init file outside the patterns
- **WHEN** the robot.toml contains `parse-include = ["docs/*.md"]`, on Robot Framework 7.5.1, and `tests/__init__.robot.md` exists
- **THEN** RobotCode serves `tests/__init__.robot.md`
