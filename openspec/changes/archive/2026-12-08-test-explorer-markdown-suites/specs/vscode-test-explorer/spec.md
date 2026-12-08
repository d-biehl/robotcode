## ADDED Requirements

### Requirement: Markdown suites are followed like Robot Framework files

The Test Explorer SHALL take a file for a Robot Framework file when its extension is one of the Markdown format's extensions that `robotcode discover info` lists for the workspace folder's profiles. Editing such a file, also before it is saved, and creating, changing or deleting it, in VS Code or outside, SHALL update the tree without a manual refresh, as for a `.robot` file. Other Markdown files SHALL start no discovery.

#### Scenario: Test added to a Markdown suite in the editor

- **WHEN** a folder's robot.toml sets no `extensions`, Robot Framework 7.5.1 is selected, the tree shows `tests/shop.robot.md` as the suite "Shop", and the user writes the test "Pay By Card" in a `robotframework` code block of that file without saving it
- **THEN** within a few seconds the tree shows "Pay By Card" in "Shop", and the editor shows a run button at its line

#### Scenario: First test in a new Markdown file

- **WHEN** in that folder the user creates `tests/refunds.robot.md` in VS Code and writes a `robotframework` code block with the test "Refund Order", without saving it
- **THEN** within a few seconds the tree shows the suite "Refunds" with "Refund Order"

#### Scenario: Markdown suite created in a terminal

- **WHEN** a file `tests/invoices.robot.md` with one test in a `robotframework` code block is created outside VS Code
- **THEN** within a few seconds the tree shows the suite "Invoices" with that test

#### Scenario: Folder with Markdown suites copied in

- **WHEN** a folder `returns` whose only suite file is `orders.robot.md` is copied into `tests/` with `cp -r`
- **THEN** within a few seconds the tree shows the suite "Returns" with the suite "Orders" below it

#### Scenario: md in extensions

- **WHEN** the robot.toml contains `extensions = "robot:md"`, and the user adds a test to a `robotframework` code block of `docs/guide.md`
- **THEN** within a few seconds the tree shows the test in the suite "Guide"

#### Scenario: Markdown file that Robot Framework does not parse

- **WHEN** the robot.toml sets no `extensions`, and the user edits and saves `README.md`, also inside a `robotframework` code block
- **THEN** no discovery of tests starts
