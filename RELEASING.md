# Releasing

This repo uses Conventional Commits and reviewed, batched releases. Ordinary
application PRs merge to protected master with changelog fragments and run CI,
but do not publish production Docker images or GitHub releases. A separate
release-preparation PR archives pending notes and triggers publication after
review. Markdown/dev-dependency-only PRs still run CI and can omit fragments.
Manual release repair remains available.

## Version Bumps

The release workflow follows this rule:

- `feat:` -> minor release
- `fix:` -> patch release
- `feat!:` or `BREAKING CHANGE:` -> major release
- anything else -> patch release

The highest applicable bump across merged commits since the last reachable
release tag wins; multiple fixes do not reserve multiple versions.

That matches the Conventional Commits and SemVer guidance used by the CI workflow.

## What Counts As `feat`

Use `feat` when you add a new user-facing capability or workflow, for example:

- a new page
- a new browse view
- a new import or sync flow
- a new dashboard shortcut

## What Stays As `fix`

Use `fix` when you correct behavior, handle edge cases, or make the existing flow
more accurate without adding a new capability.

## What Stays Out Of Version Bumps

Use `docs`, `style`, `test`, or `refactor` for:

- copy updates
- layout polish
- test-only changes
- internal cleanup that does not change behavior

## Practical Rule Of Thumb

If a user can do something they could not do before, consider `feat`.
If the app just does the same thing more correctly, consider `fix`.

## Quick Check Before Pushing

- Make sure the commit message type matches the change.
- Use a `feat:` commit message only for a new capability.
- If the change is only a bug fix or cleanup, keep it as `fix:` or another non-feature type.

## Authentication-breaking releases

When an authentication change removes a supported login or setup path, use
`feat!:` and include an upgrade note. The current setup model uses a one-time
`INITIAL_SETUP_TOKEN` only to create the first local administrator at `/setup`.
It never grants an administrator session. Before deploying the breaking removal
of `ADMIN_TOKEN`, ensure an existing installation has a working named local or
proxy administrator; remove `ADMIN_TOKEN` after deployment. For a fresh local or
hybrid installation, set a long random `INITIAL_SETUP_TOKEN`, complete `/setup`,
then remove that value. Roll back the container image if account access has not
been verified; the user database is additive and does not need to be recreated.

## Curated changelog and release notes

Add a unique Markdown file in `changelog.d/` alongside each release-producing
PR. Use descriptive names such as `fix-login.md`. A fragment contains one or
more nonempty category headings and single-line bullets, for example:

```markdown
### Fixed

- Preserve the current collection when a sync fails.
```

Categories: Added, Changed, Deprecated, Removed, Fixed, Security, Docs.
Use meaningful, user-facing notes; include upgrade steps and rollback
limitations for breaking authentication, configuration or schema changes.
Runtime dependency updates need a fragment; Markdown/development-dependency-only
changes may omit one. Do not edit or reserve versions in CHANGELOG.md in ordinary
PRs. CI validates fragments and prevents deletion before release preparation.

### Preparing a release

1. Fetch current master and tags, then create a clean release branch from master:
   `git fetch origin master --tags` and
   `git switch -c release/next origin/master`.
2. Run `python -m scripts.prepare_release prepare`. This selects the next version
   from the merged commit range, combines all pending fragments and any existing
   Unreleased entries, archives them with a UTC date, and removes the consumed
   files. The command prints the required PR title.
3. Review the diff and commit only CHANGELOG.md and the fragment deletions.
   Open a PR with the printed title, e.g. `chore(release): v3.4.0`.
4. CI verifies the exact archive against the current base, including all pending
   notes, the computed version and history. If master advances with additional
   notes or a different version bump, recreate the preparation from the updated
   master and re-run checks. Do not resolve this by dropping fragments.
5. Squash merge with the printed title as the commit subject. The release
   workflow revalidates the merged commit against its first parent before tagging
   it, building the image, and publishing GitHub release notes. It never commits
   to master and never bypasses branch protection.

To check a committed preparation on its release branch without creating tags:
`python -m scripts.prepare_release verify --base HEAD^ --title "chore(release): vX.Y.Z"`.
The release workflow only runs publication for a release-preparation merge
or explicit repair. Normal app PRs therefore wait until you merge a release PR
before their changes reach the stable/latest images. Preview builds retain the
existing opt-in Docker label behavior.

Existing tags and releases are left untouched on reruns. Discord notifications
continue to report actual releases with curated notes. Do not run
`scripts/release_tag.sh` without `--check` for local validation: it pushes a tag.

Historical repair tags without the changelog tooling retain GitHub-generated
notes. The changelog includes a selective historical backfill verified against published
GitHub releases and their associated PRs. Dates use the UTC publication date.
Omitted versions remain available in GitHub Releases. When extending the backfill,
verify versions and dates, link the original release, and avoid inferring release
contents from commit titles alone.
