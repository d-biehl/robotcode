## MODIFIED Requirements

### Requirement: Completion settings take effect

The Editing page SHALL offer "Filter default language", "Header style", "Hide private keywords", "Hide deprecated keywords", "Suggest on indentation" and "Suggest on separator", and the language server SHALL use their values after the user applies them. The header style SHALL be sent only when it is not blank. Otherwise the server uses its default: `*** {name} ***` from Robot Framework 6 on, and `*** {name}s ***` before.

#### Scenario: Custom header style

- **WHEN** the user sets "Header style" to `*** {name}`, applies, and completes a section header in a suite file
- **THEN** the inserted header follows that style, for example `*** Test Cases`

#### Scenario: Blank header style

- **WHEN** the user clears "Header style" and applies
- **THEN** section header completion uses the server's default header style

#### Scenario: Filtering the default language

- **WHEN** "Filter default language" is on and a suite file starts with `Language: German`
- **THEN** section header completion offers the German headers, such as `*** Testfälle ***`, and no English ones

#### Scenario: Showing private keywords

- **WHEN** the user switches off "Hide private keywords", applies, and completes a keyword in a suite that imports a resource file with a private keyword
- **THEN** completion offers the private keyword, marked as private

#### Scenario: Hiding deprecated keywords

- **WHEN** the user switches on "Hide deprecated keywords" and applies
- **THEN** keyword completion offers no deprecated keywords

#### Scenario: Suggesting on indentation

- **WHEN** the user switches on "Suggest on indentation", applies, and types spaces at the start of an empty line in a test case
- **THEN** the completion list opens with keywords and control structures such as `FOR`

#### Scenario: Not suggesting on separator

- **WHEN** the user switches off "Suggest on separator", applies, and types spaces after `Log` in a test case
- **THEN** the completion list doesn't open by itself
