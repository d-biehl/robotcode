# Spec Delta: intellij-settings

## MODIFIED Requirements

### Requirement: Cache and library settings of the Analysis page

The "Analysis" sub-page SHALL also have these settings, and the language server SHALL use their values after the user applies them:

- save location of the cache: "IDE system directory", the default, or "Project folder";
- ignored libraries, ignored variables and libraries whose arguments are ignored, all empty by default;
- global library search order, empty by default;
- load library timeout in seconds: a whole number from 1 to 3600, or empty, which is the default;
- evaluate Python in variables: "From robot.toml", the default, "On" or "Off".

#### Scenario: Default save location

- **WHEN** the user opens the "Analysis" sub-page of a project without stored settings
- **THEN** the save location is "IDE system directory"

#### Scenario: Python in variables from robot.toml

- **WHEN** the choice for evaluating Python in variables is "From robot.toml"
- **THEN** the settings tree contains no `evaluatePythonInVariables`, and the value from `robot.toml` or the default, off, applies

#### Scenario: Python in variables switched on

- **WHEN** the user chooses "On" for evaluating Python in variables and applies
- **THEN** the settings tree contains `evaluatePythonInVariables` with `true` in `robotcode.analysis.robot`
