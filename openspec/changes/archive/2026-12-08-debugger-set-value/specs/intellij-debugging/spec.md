## ADDED Requirements

### Requirement: Set Value for the variables of every frame and scope

While a run is paused, Set Value SHALL be offered for the variables of the Local scope of every frame and for the variables of the Test, Suite and Global groups, and the change SHALL apply to the scope the variable is shown under. Set Value SHALL NOT be offered for items of lists and dictionaries.

#### Scenario: Suite variable

- **WHEN** the run is paused in a keyword and the user sets a variable in the Suite group to `'changed'`
- **THEN** the Suite group shows `'changed'`, and the rest of the run uses `'changed'`

#### Scenario: Local variable of an outer frame

- **WHEN** the run is paused in a keyword, the user selects the frame of its caller and sets a variable of that frame's Local scope to `'changed'`
- **THEN** the variable changes in that frame, and the paused keyword's own variables stay unchanged

#### Scenario: Not offered for list items

- **WHEN** the user expands a list variable and opens the context menu of one of its items
- **THEN** Set Value is not available

## MODIFIED Requirements

### Requirement: Set Value evaluates the new value

A value entered with Set Value SHALL be evaluated as the debugger evaluates it: a value that is exactly one variable gives that variable's value, and any other value is a Python expression in which Robot Framework variables are replaced. After a successful change, the Variables view and the rest of the run SHALL use the new value. A value the debugger rejects SHALL show the debugger's error message and leave the variable unchanged.

#### Scenario: Change a variable

- **WHEN** the run is paused before `Log    ${x}`, the user sets `${x}` to `'changed'` and resumes
- **THEN** the Variables view shows `'changed'` for `${x}` before the resume, and `Log    ${x}` logs `changed`

#### Scenario: Invalid value

- **WHEN** the user sets `${x}` to the bare word `changed`
- **THEN** the IDE shows the debugger's error message and `${x}` keeps its value

## REMOVED Requirements

### Requirement: Set Value for variables of the paused keyword or test

**Reason**: The debugger now changes a variable in the scope it is shown under, so the plugin no longer has to limit Set Value to the Local scope of the innermost frame.

**Migration**: None; "Set Value for the variables of every frame and scope" offers Set Value in more places.
