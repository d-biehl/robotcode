# Spec Delta: intellij-settings

## ADDED Requirements

### Requirement: Python evaluation on the Analysis page

The "Analysis" sub-page SHALL have a choice for the capability Python evaluation, next to the load library timeout: "From robot.toml", the default, "Allow" or "Deny". The language server SHALL use it after the user applies it.

#### Scenario: Python evaluation from robot.toml

- **WHEN** the choice for Python evaluation is "From robot.toml"
- **THEN** the settings tree contains no `python-evaluation` in `robotcode.analysis.capabilities`, and the entry from `robot.toml` or the default, deny, applies

#### Scenario: Python evaluation allowed

- **WHEN** the user chooses "Allow" for Python evaluation and applies
- **THEN** the settings tree contains `python-evaluation` with `"allow"` in `robotcode.analysis.capabilities`
