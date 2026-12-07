## ADDED Requirements

### Requirement: Uploads to the VS Code Marketplace need no stored token

The CI SHALL authenticate every upload of a release or a dev build to the VS Code Marketplace through the Marketplace's Trusted Publishing for the workflow `publish.yml`, and SHALL NOT use a stored Marketplace token for it.

#### Scenario: Nightly dev build without a stored token
- **WHEN** the nightly upload publishes the new dev build 2.9.100003, and the repository has no secret `VSCE_PAT`
- **THEN** the VS Code Marketplace accepts the dev build as a pre-release

#### Scenario: Release without a stored token
- **WHEN** version 2.9.0 is released, and the repository has no secret `VSCE_PAT`
- **THEN** the VS Code Marketplace accepts 2.9.0

#### Scenario: No Trusted Publishing policy
- **WHEN** the Marketplace has no Trusted Publishing policy for `publish.yml` of this repository, and the nightly upload has a new dev build
- **THEN** Open VSX and the JetBrains channel `dev` still get the dev build, and the run fails with the Marketplace's error message in its log
