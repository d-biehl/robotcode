# Proposal: vscode-marketplace-trusted-publishing

## Why

The uploads to the VS Code Marketplace, the nightly pre-releases and the releases, authenticate with the secret `VSCE_PAT`, a global Azure DevOps personal access token. Azure DevOps retires global PATs on January 27, 2027 (postponed from December 1, 2026). From then on neither dev builds nor releases reach the VS Code Marketplace (#704). The token still works today.

## What Changes

- Both jobs of `publish.yml` that upload to the VS Code Marketplace, `dev` and `release`, publish with `vsce publish --oidc`, the Marketplace's Trusted Publishing for GitHub Actions: the run's GitHub OIDC token is exchanged for a Marketplace token that lasts at most 15 minutes. No secret is stored for it.
- The two jobs get the permission `id-token: write`; the step environments no longer get `VSCE_PAT`.
- The maintainer creates a Trusted Publishing policy for the publisher `d-biehl` that names `robotcodedev/robotcode` and the workflow `publish.yml`, and deletes the secret `VSCE_PAT` once a dev build has been published this way.
- Unchanged: Open VSX with `OVSX_PAT`, PyPI, the JetBrains Marketplace, and that a failed upload to one store doesn't stop the others.

## Capabilities

### New Capabilities

<!-- none -->

### Modified Capabilities

- `release-publishing`: a new requirement that uploads to the VS Code Marketplace need no stored token.

## Impact

- `.github/workflows/publish.yml`: permissions of the jobs `dev` and `release`, the environments of their publish steps.
- `scripts/publish.py`, `scripts/publish_dev.py`: `--oidc` for `vsce publish`.
- A manual step on the Marketplace's publisher management page, and deleting the secret `VSCE_PAT` afterwards.
- No change to the extension, the packages or the docs for users.
