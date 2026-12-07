# Design: vscode-marketplace-trusted-publishing

## Context

See proposal.md for the problem. Verified facts (2026-12-07):

- **The token.** `VSCE_PAT` is a repository secret from 2025-02-28; `publish.yml` uses no GitHub environment, so the repository secret is what the steps get. It still published 2.8.100264 on 2026-12-04 and 2.8.100276 on 2026-12-07.
- **The deadline.** The Azure DevOps blog moved the retirement of global PATs from December 1, 2026 to January 27, 2027 (update of October 23, 2026). The VS Code docs on publishing still name December 1.
- **Trusted Publishing.** For GitHub Actions the Marketplace supports `vsce publish --oidc`: vsce requests a GitHub OIDC token for the audience `marketplace.visualstudio.com` and exchanges it for a Marketplace token valid for at most 15 minutes; each OIDC token can be exchanged once, and vsce doesn't fall back to a PAT when the exchange fails. It needs the job permission `id-token: write` and a Trusted Publishing policy on the publisher management page with the repository owner, the repository, the workflow file name and, if the job uses one, the environment. The installed `@vscode/vsce` is 4.1.1 and lists `--oidc` in `vsce publish --help`.
- **Where vsce runs.** `scripts/publish_dev.py` (`publish_vscode`, job `dev`) runs `npx vsce publish --packagePath <vsix> --pre-release --skip-duplicate`; `scripts/publish.py` (`main`, job `release`) runs `npx vsce publish -i <vsix> --skip-duplicate` for releases only. Each job calls vsce once per run. Both scripts collect failed stores and exit with an error at the end, so the other stores still get their uploads.
- **Permissions today.** The workflow grants `actions: read` and `contents: read`; the job `release` overrides them with `actions: read` and `contents: write`; the job `dev` has none of its own.
- **One workflow.** The requirement "Releases and dev builds are published by one workflow" already makes `publish.yml` the only file that uploads, so one policy covers releases and dev builds.

## Goals / Non-Goals

**Goals:**
- No stored token for the VS Code Marketplace; releases and dev builds keep reaching it after January 27, 2027.

**Non-Goals:**
- Open VSX, PyPI and the JetBrains Marketplace: their tokens are not affected by the Azure DevOps retirement.
- A fallback to `VSCE_PAT`: vsce doesn't offer one with `--oidc`, and the token stops working anyway.

## Decisions

### D1: Trusted Publishing with `vsce publish --oidc`

Both vsce calls get `--oidc`; the publish steps no longer get `VSCE_PAT`.

Alternatives considered:
- Microsoft Entra ID with a managed identity and `vsce publish --azure-credential`: needs an Azure subscription and a login step; the VS Code docs recommend it only for Azure Pipelines.
- An organization-scoped PAT: Marketplace publishing takes only global PATs, which are the ones being retired.

### D2: `id-token: write` only for the two jobs

The job `dev` gets its own permissions, `actions: read`, `contents: read` and `id-token: write`; the job `release` adds `id-token: write` to its own. The workflow-wide permissions stay read-only, so a job that doesn't publish can't request an OIDC token.

### D3: The order of the switch

1. The maintainer creates the policy (publisher `d-biehl`, owner `robotcodedev`, repository `robotcode`, workflow `publish.yml`, no environment) before the change is pushed; without it every VS Code upload fails from the next nightly run on.
2. The change is pushed; the next dev build with a new version shows whether the exchange works.
3. Only then the maintainer deletes `VSCE_PAT`.

The commit refers to #704 without closing it; the issue is closed after step 3. A failing switch is undone by reverting the commit while `VSCE_PAT` still exists.

## Risks / Trade-offs

- [The policy doesn't match the run, for example a wrong owner or file name] → the VS Code step fails with the Marketplace's message and the other stores still get their uploads (requirement "A failed upload of a dev build doesn't stop the other uploads"); fix the policy and start the workflow again.
- [A dev build in the window between the push and the first new version only skips] → `--skip-duplicate` may answer before any token is needed, so only an upload of a new version proves the exchange; task 3.1 waits for one.
