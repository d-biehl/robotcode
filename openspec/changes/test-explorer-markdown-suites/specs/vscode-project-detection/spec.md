## ADDED Requirements

### Requirement: Markdown suites make a folder a Robot Framework project

The extension SHALL count a file with the extension `.robot.md` as a Robot Framework file when it detects whether a workspace folder is a Robot Framework project, also when such a file is created, with the same skipped folders as for `.robot` files. A workspace folder with such a file SHALL activate RobotCode when VS Code opens it. Other Markdown files SHALL NOT make a folder a project.

#### Scenario: Markdown suite in the folder

- **WHEN** VS Code opens a workspace folder that contains only `README.md` and `tests/shop.robot.md`, without a `robot.toml`, `pyproject.toml` or `requirements.txt`, and its Python environment has Robot Framework 7.5.1
- **THEN** RobotCode becomes active and takes the folder up, and the folder's language server starts before any document is opened

#### Scenario: Markdown suite created

- **WHEN** `tests/shop.robot.md` is created in a workspace folder that contains only `package.json`, `README.md` and TypeScript files, while RobotCode is active, the folder's Python environment has Robot Framework 7.5.1, and nobody opens the file
- **THEN** the folder is taken up and its language server starts

#### Scenario: Other Markdown files

- **WHEN** a workspace folder contains only `package.json`, `README.md` and `docs/guide.md`
- **THEN** it is no Robot Framework project

#### Scenario: Markdown suite in a skipped folder

- **WHEN** the only Markdown suite of a workspace folder is `node_modules/fake-pkg/docs/example.robot.md`
- **THEN** it is no Robot Framework project

### Requirement: A folder of Markdown suites is a project only with Robot Framework 7.5.1

A workspace folder that is a Robot Framework project only through its `.robot.md` files SHALL count as one only while the Robot Framework of its Python environment reads Markdown suites, from 7.5.1 on. Otherwise it SHALL get no environment message, no language server and no tests, also when Robot Framework is missing, and RobotCode SHALL check it again when its Python environment changes or the language servers restart.

#### Scenario: Robot Framework 7.4

- **WHEN** VS Code opens a workspace folder that contains only `README.md` and `tests/shop.robot.md`, and its Python environment has Robot Framework 7.4
- **THEN** no language server starts, no RobotCode message appears, and the Testing view shows nothing of RobotCode

#### Scenario: Robot Framework missing

- **WHEN** the Python environment of that folder has no Robot Framework
- **THEN** no language server starts and no RobotCode message appears

#### Scenario: Python environment with Robot Framework 7.5.1 selected

- **WHEN** for the folder of the first scenario a Python environment with Robot Framework 7.5.1 is selected
- **THEN** the language server starts, and the tree shows the tests of `tests/shop.robot.md`

#### Scenario: Robot Framework file added

- **WHEN** `tests/orders.robot` with one test is created in the folder of the first scenario, while its environment still has Robot Framework 7.4
- **THEN** the language server starts, and the tree shows the suite "Orders"

#### Scenario: Folder with a robot.toml

- **WHEN** a workspace folder has a `robot.toml` and `tests/shop.robot.md` and no other Robot Framework file, and its Python environment has Robot Framework 7.4
- **THEN** the language server starts as for any project with a `robot.toml`
