# Changelog

## Unreleased

- Session logs are now one file per session, so parallel sessions no longer conflict in them
  when merged. Existing daily logs are still read and never changed. Upgrade all the skills
  together.
- `install.py` upgrades skills you haven't edited. Before, any older version was treated as
  a local edit and the install stopped. Edited files still stop it before anything is written.
- `/end` and `/update` check off finished items in the task file, so the next `/start` no
  longer reports them as overdue.
- `/update` moves the old `Last Updated` line to `current-log.md` instead of overwriting it.
- `/end` clears leftover template placeholders from `current.md`.
- `/recover` recognizes squash-merged branches, lists stashes, saves commits that only a
  worktree entry holds before pruning, and keeps a worktree that still has ignored files.
- `/reconcile` lists committed and uncommitted changes for every worktree and uses a Git
  trial merge to decide whether two sessions conflict.
- `overlap.py` reports edits to neighbouring lines as `overlapping`, because Git conflicts on
  them. It used to call them `disjoint`.
- README: when to use this repo, agent-context-os or agent-skills.

## 0.1.0 — 2026-07-13

Initial release. Consolidates the workspace-lifecycle skills that graduated from
[claude-code-skills](https://github.com/conorbronsdon/claude-code-skills): the bundled
`session-management` skill split into per-command skills, plus `reconcile` and `recover`.

- `skills/start`, `skills/update`, `skills/end`, `skills/today` — the session lifecycle,
  each `disable-model-invocation: true` (user-timed, zero ambient context). Carries the full
  rule set: the `Last Updated` chain protocol, the decision-log rejected-alternatives
  column, memory-proposal friction check, and the `/end` git safety check.
- `skills/reconcile`, `skills/recover` — read-only, model-invocable hygiene scans with
  approval-gated fixes. Includes the hardened default-branch detection, intent-over-recency
  drift rule, and unknown-activity classification for possibly-live worktrees.
- Configurable state layout via an optional `workspace.yaml` (`state_dir`, `sessions_dir`,
  `task_files`, staleness thresholds); documented in the README and `docs/state-model.md`.
  Skills default to `state/`, `sessions/`, `TODO.md` when absent.
- `templates/` — starter `current.md`, `decisions.md`, `weekly-priorities.md`,
  `blockers.md`.
- `docs/state-model.md` — the shared state model, referenced by every skill.
- `scripts/validate_skill.py` (vendored from agent-skill-builder @ 1337c4f) + `test` CI that
  validates all `skills/*`.
