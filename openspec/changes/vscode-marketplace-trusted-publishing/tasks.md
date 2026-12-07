# Tasks: vscode-marketplace-trusted-publishing

## 1. Policy on the Marketplace (maintainer)

- [ ] 1.1 On https://marketplace.visualstudio.com/manage, open the publisher `d-biehl`, select **Trusted Publishing** and create a policy with the owner `robotcodedev`, the repository `robotcode`, the workflow `publish.yml` and no environment (design D3). Verify that the policy is listed there.

## 2. Workflow and scripts

- [ ] 2.1 In `.github/workflows/publish.yml`, give the job `dev` the permissions `actions: read`, `contents: read` and `id-token: write`, add `id-token: write` to the permissions of the job `release` (design D2), and remove `VSCE_PAT` from the environments of the step "publish the VS Code extension of the latest build of main as pre-release" and of the step "publish vsix, python packages and jetbrains plugin". Verify that the file still parses (`python -c "import yaml, sys; yaml.safe_load(open(sys.argv[1]))" .github/workflows/publish.yml`) and that `git diff` shows only these changes.
- [ ] 2.2 Add `--oidc` to the `vsce publish` calls in `scripts/publish_dev.py` and `scripts/publish.py` (design D1), and say in the comment of `publish_vscode` that the VS Code Marketplace uses the run's OIDC token and Open VSX the environment variable `OVSX_PAT`. Verify with `hatch run lint:all` and that `npx vsce publish --help` lists `--oidc`; don't run `vsce publish` locally.

## 3. After the push (needs the CI)

- [ ] 3.1 After task 1.1 and the push, when a build on `main` has produced a new version of the VS Code extension, let the nightly run or a run started by hand publish it, and verify in the log of the VS Code step that it says `Published d-biehl.robotcode v…` and that the step's environment has no `VSCE_PAT`.
- [ ] 3.2 Delete the secret `VSCE_PAT` (maintainer), verify that the next run with a new version publishes to the VS Code Marketplace again, and close #704 with a comment that says so.
