# Tasks

## 1. Before

- [x] 1.1 Use the isolated VS Code harness (`playground/robotcode-demo/vscode/`, without the agent environment variables) with the current build. Open a folder whose robot.toml sets no `extensions`, with Robot Framework 7.5.1 selected. Run the six scenarios of the requirement "Markdown suites are followed like Robot Framework files". For each, record whether the tree updates without **Refresh Tests**, and count the discoveries in the RobotCode log (`executeRobotCode: … discover --read-from-stdin all`). Verify that the first five scenarios fail and that editing `README.md` starts no discovery. Then open a second folder that contains only `README.md` and `tests/shop.robot.md`, without a `robot.toml`, `pyproject.toml` or `requirements.txt`, and verify that RobotCode does not become active and no language server starts.

## 2. Markdown extensions per folder

- [x] 2.1 In `vscode-client/extension/languageclientsmanger.ts`:
  - Add a pure function that turns `documentFormats` into the Markdown extensions, and the suffix match of design D3.
  - Record each folder's extensions right after `getDocumentFormats`. Remove them when the client does not start and in `stopAllClients` (D2).
  - Add a public check whether a path has one of its folder's Markdown extensions.

  Verify with unit tests in `vscode-client/test/documentFormats.test.ts`: `shop.robot.md` and `SHOP.ROBOT.MD` match `robot.md`, `README.md` does not; `shop.robot.md` and `README.md` match `md`; formats without `markdown` give no extensions. Then run `npm run lint`, `npm run compile` and `xvfb-run -a npm test`.

## 3. Test Explorer

- [x] 3.1 In `vscode-client/extension/testcontrollermanager.ts`, make `onFileEvent` and `containsRobotFile` take a path with one of its folder's Markdown extensions for a Robot Framework file, and make `openDocumentsOf` add the open `file` documents with such a path (D3, D4). Verify with `npm run lint` and `npm run compile`. Then run the scenarios of 1.1 in the harness with the new build: the first five update the tree within a few seconds (the first one with a run button at the new test in the editor), editing `README.md` starts no discovery, and editing a `.robot` file updates the tree as before.

## 4. Project detection

- [x] 4.1 In `vscode-client/extension/languageclientsmanger.ts`, make `robotProjectKind` (after `isRobotProject`) and `onFileCreated` count `robot.md` next to `fileExtensions`. In `package.json`, add `robot.md` to the `workspaceContains` activation event (D6). Verify with tests in `vscode-client/test/projectDetection.test.ts`: a folder with only `README.md` and `tests/shop.robot.md` is a project, a folder with `package.json`, `README.md` and `docs/guide.md` is none, and `node_modules/fake-pkg/docs/example.robot.md` does not count. Then run `npm run lint`, `npm run compile` and `xvfb-run -a npm test`. In the harness with the new build, run the scenarios of the requirement "Markdown suites make a folder a Robot Framework project": the folder from 1.1 activates RobotCode at startup, its language server starts and the tree shows its test; creating `tests/shop.robot.md` in a folder with only `package.json`, `README.md` and TypeScript files takes it up. Use an environment with Robot Framework 7.5.1.

## 5. Robot Framework 7.5.1 for folders of Markdown suites

- [x] 5.1 In `bundled/tool/utils/check_robot_version.py`, also print whether Robot Framework reads Markdown suites, from `MARKDOWN_SUPPORTED` of `robotcode.robot.document_formats`, and pass it on in `checkRobotVersion` (`vscode-client/extension/pythonmanger.ts`) (D7). Verify by running the script with the interpreters of `hatch env find test.rf74` and `test.rf75`: false with Robot Framework 7.4, true with 7.5.1, and `ok` as before. Run `ruff check` and `ruff format --check` on the script.
- [x] 5.2 In `languageclientsmanger.ts`, make `robotProjectKind` tell whether a folder is a project only through its `.robot.md` files. When the environment check of such a folder finds no Robot Framework that reads Markdown suites, or another problem, make the folder count as no project, without taking it up, environment message, polling or language server, and detect it again on environment events and restarts (D7). Verify with tests in `vscode-client/test/projectDetection.test.ts`: the kind for a folder with only `.robot.md` files, with `.robot.md` and `.robot` files, and with `.robot.md` files and a `robot.toml`. Then run `npm run lint`, `npm run compile` and `xvfb-run -a npm test`. In the harness, run the scenarios of the requirement "A folder of Markdown suites is a project only with Robot Framework 7.5.1": Robot Framework 7.4 and no Robot Framework stay quiet, selecting an environment with 7.5.1 starts the language server and shows the tests, an added `.robot` file starts it with 7.4, and a folder with a `robot.toml` starts it with 7.4.

## 6. Docs

- [x] 6.1 In `docs/src/content/docs/guides/robot-toml/markdown-suites.md`, remove the limit "The Test Explorer does not refresh its tests when a Markdown file changes." In the VS Code part of the page, say that the Test Explorer shows the tests of Markdown suites and follows their changes, also unsaved ones. In `docs/src/content/docs/guides/vscode/test-explorer.mdx`, name Markdown suites where the page says when the tree updates. In `docs/src/content/docs/guides/vscode/configuration.mdx`, name `.robot.md` files where the page says what makes a folder a Robot Framework project, and that a folder with only such files counts from Robot Framework 7.5.1 on. Verify with `npm run docs:build` and a look at the three pages in `npm run docs:dev`.

## 7. Verification

- [x] 7.1 Run `npm run lint`, `npm run compile` and `xvfb-run -a npm test` and confirm that they pass. Confirm with `git status` that only the files named in proposal.md (Impact) changed.

## Workflow follow-up

- Archive the change after review, then run `openspec validate --specs --strict`.
