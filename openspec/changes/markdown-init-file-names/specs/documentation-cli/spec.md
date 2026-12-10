## MODIFIED Requirements

### Requirement: Suite initialization file as target

A TARGET SHALL also be the path of a suite initialization file, a file whose name is `__init__.` followed by an extension Robot Framework parses with the configuration, case ignored, such as `__init__.robot` or `__init__.robot.md`: the keywords of its keyword section are documented under the name Robot Framework gives the suite of its directory, with the type `SUITE`, on every supported Robot Framework version, as Libdoc has documented `__init__.robot` since RF 6.0.

#### Scenario: Initialization file as JSON
- **WHEN** `robotcode --format json doc lib 01__my_suite/__init__.robot` is run for an initialization file with the keyword `Init Kw`
- **THEN** the object has the `type` `SUITE` and lists `Init Kw`

#### Scenario: Initialization file in Markdown
- **WHEN** `robotcode --format json doc lib my_suite/__init__.robot.md` is run on Robot Framework 7.5 or later, for an initialization file with a `Suite Setup` setting and the keyword `Init Kw`
- **THEN** the object has the `name` `My Suite` and the `type` `SUITE`, lists `Init Kw`, and no error is reported

#### Scenario: Extension the configuration does not register
- **WHEN** `robotcode --format json doc lib my_suite/__init__.md` is run on Robot Framework 7.5 or later and the robot.toml does not add `md` to `extensions`
- **THEN** the file is not documented as the suite of `my_suite`
