## Summary
<!-- Brief description of what changed and why -->

## Type of change

- [ ] 🐛 Bug fix
- [ ] ✨ New feature
- [ ] ♻️ Refactor
- [ ] 🎨 Style / UI
- [ ] 📦 Dependency update
- [ ] 📝 Documentation
- [ ] 🔧 Chore / config

## What was changed
<!-- List the key files/areas touched -->

## Changelog

- [ ] Added a unique user-facing fragment under `changelog.d/`
- [ ] Release-preparation PR only: generated the versioned archive and consumed fragments
- [ ] No entry needed (explain why below)
<!-- Ordinary release-producing PRs need a fragment, including runtime
dependency updates. Only a separate reviewed release-preparation PR generated
by scripts.prepare_release edits CHANGELOG.md and deletes consumed fragments.
See RELEASING.md. -->

## Related documentation

- [ ] Reviewed related documentation and updated it where needed
<!-- Consider README.md, RELEASING.md, SECURITY.md, and docs/ for affected setup,
configuration, workflows, or security behavior. Update AGENTS.md when architecture,
validation commands, or repository conventions change. CLAUDE.md imports AGENTS.md;
keep shared instructions there. Explain any intentionally deferred updates below. -->

## Testing

- [ ] Tested locally in Docker
- [ ] Tested the affected page(s) in browser
- [ ] `ruff check` passes with no new errors
<!-- List checks actually run and their results. For documentation-only changes,
describe link/path and diff checks; leave unrun Docker/browser/code checks unchecked. -->

## DB / environment changes

- [ ] No DB schema changes
- [ ] No new environment variables
<!-- If yes to either, describe below -->
<!-- For breaking changes, include required upgrade steps and rollback limitations
in CHANGELOG.md as well. Use a breaking Conventional Commit title (feat!: ...)
or a BREAKING CHANGE: footer so automatic versioning selects a major release. -->

## Notes for reviewer
<!-- Anything else worth knowing: migration details, env vars added, scraper behavior, known edge cases -->
