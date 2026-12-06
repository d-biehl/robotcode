# completion-triggers Specification

## Purpose

Decides when spaces and tabs typed in a Robot Framework file open the completion list by themselves, so that indenting a line doesn't offer completions while a separator before an argument still does.

## Requirements

### Requirement: Indenting doesn't open the completion list

When typed spaces or a tab ask for completion and only whitespace precedes the cursor in the line, the language server SHALL offer nothing while `robotcode.completion.suggestOnIndentation` is off, which is the default. While it is on, it SHALL offer what it offers there on request.

#### Scenario: Indenting a step

- **WHEN** the user types four spaces at the start of an empty line in a test case, and the editor asks for completion because of the typed space
- **THEN** the language server offers nothing

#### Scenario: Indenting inside a FOR loop

- **WHEN** the user types eight spaces at the start of an empty line inside a `FOR` loop, and the editor asks for completion because of the typed space
- **THEN** the language server offers nothing

#### Scenario: Indenting with a tab

- **WHEN** the user types a tab at the start of an empty line in a test case, and the editor asks for completion because of the typed tab
- **THEN** the language server offers nothing

#### Scenario: Suggesting on indentation switched on

- **WHEN** `robotcode.completion.suggestOnIndentation` is on and the user types four spaces at the start of an empty line in a test case
- **THEN** the language server offers keywords and control structures such as `FOR` and `IF`

### Requirement: Completion on request at an indented line

Asking for completion explicitly or by typing a letter SHALL offer completions at an indented line, whatever the value of `robotcode.completion.suggestOnIndentation`.

#### Scenario: Ctrl+Space after the indentation

- **WHEN** the user asks for completion with <kbd>Ctrl+Space</kbd> after four spaces at the start of an empty line in a test case
- **THEN** the language server offers keywords and control structures such as `FOR`

#### Scenario: Typing a letter after the indentation

- **WHEN** the user types `L` after four spaces at the start of a line in a test case
- **THEN** the language server offers keywords such as `Log`

### Requirement: A separator after content opens the completion list

When two or more spaces or a tab typed after the content of a line ask for completion, the language server SHALL offer what fits at the cursor while `robotcode.completion.suggestOnSeparator` is on, which is the default, and SHALL offer nothing while it is off. Asking for completion explicitly or by typing a letter SHALL offer completions there either way, and the signature help SHALL NOT depend on the setting.

#### Scenario: Before an argument

- **WHEN** the user types four spaces after `Log` in a test case
- **THEN** the language server offers the named arguments of `Log`, such as `level=`

#### Scenario: After an assignment

- **WHEN** the user types four spaces after `${x}=` in a test case
- **THEN** the language server offers keywords

#### Scenario: After a setting

- **WHEN** the user types four spaces after `Library` in the `*** Settings ***` section
- **THEN** the language server offers library names such as `Collections`

#### Scenario: Suggesting on separator switched off

- **WHEN** `robotcode.completion.suggestOnSeparator` is off and the user types four spaces after `Log` in a test case
- **THEN** the language server offers nothing

#### Scenario: Ctrl+Space while suggesting on separator is off

- **WHEN** `robotcode.completion.suggestOnSeparator` is off and the user asks for completion with <kbd>Ctrl+Space</kbd> after `Log` and four spaces
- **THEN** the language server offers the named arguments of `Log`, such as `level=`

#### Scenario: Signature help while suggesting on separator is off

- **WHEN** `robotcode.completion.suggestOnSeparator` is off and the user types four spaces after `Log` in a test case
- **THEN** the signature help of `Log` is shown

### Requirement: A space inside a cell opens the completion list

A single space typed inside a cell, such as between the words of a keyword name, SHALL ask for and get completions as before, whatever the values of `robotcode.completion.suggestOnIndentation` and `robotcode.completion.suggestOnSeparator`.

#### Scenario: Keyword name with spaces

- **WHEN** both settings are off and the user types `Should Be ` with one space after `Be` in a test case
- **THEN** the language server offers keywords, among them `Should Be Equal`
