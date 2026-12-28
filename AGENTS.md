# BrainrotShop agent instructions

## Project

- Python project with application code under `app/`, tests under `tests/`, and pytest in GitHub Actions.
- Read the relevant models, repositories, services, CLI/API entry points, and tests before changing behavior. Preserve the existing architecture unless an issue requires a concrete change.
- Treat each GitHub issue as a separate change and open one pull request per issue. Include `Closes #<number>` in that issue's PR.
- Do not start work outside the accepted issue scope. Check for an existing PR before implementing an issue.
- Changes to `master` go through pull requests and require the `test` GitHub Actions check to pass.

## Reusable workflows

Use the installed skills under `.agents/skills/` when applicable:

- `issue-flow` to sequence existing issues.
- `implement-issue` for one accepted issue.
- `verify-change` for the repository's relevant checks and behavior.
- `review-pr` for an independent review before delivery.
- `github-flow` for branch, commit, and PR conventions.
- `debug-with-evidence` for bugs and regressions.

Project and issue requirements take precedence over reusable defaults. Do not claim checks passed unless they ran successfully. Do not merge pull requests unless explicitly authorized.
