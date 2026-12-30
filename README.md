# agent-workspace

> **Maintenance mode.** This project is stable and receives security fixes. New features aren't planned, but issues and pull requests are still welcome.

Memory and hygiene for agent workspaces — the lifecycle skills that give an AI coding agent
a persistent, self-maintaining sense of *where a project is*.

<p align="center">
  <img src="docs/demo.gif" width="820"
       alt="Terminal demo of a simulated Claude Code session: /start produces a briefing (date, state freshness, files changed since last session, top priorities, and 'What's the focus today?'), then /end extracts a session summary with topics, decisions and their rejected alternatives, next actions, and a git safety check." />
</p>

Agent sessions are ephemeral: close the terminal and the context is gone. These six skills
fix that with a small set of state files and the commands that keep them fresh — so every
session starts where the last one left off, decisions are recorded with the paths not
taken, and parallel sessions don't quietly corrupt each other.

## Is this the right repo?

- **Use this one** to add session commands to a project you already have. It's six skills
  and a few Markdown files in that project.
- **[agent-context-os](https://github.com/conorbronsdon/agent-context-os)** is a separate
  Git repository for your own context and workflows, shared across several coding agents.
- **[agent-skills](https://github.com/conorbronsdon/agent-skills)** is a wider collection
  (code review, fact checking and more). These skills started there and it still carries
  copies, so install the session commands from one place, not both.

## The skills

| Skill | What it does | Invocation |
|-------|--------------|------------|
| `start` | Load state, flag staleness, brief the top priorities/deadlines | user-only |
| `update` | Mid-session checkpoint — log progress, touch state only if it moved | user-only |
| `end` | Log the session, roll state, append the decision log, propose memory, check git | user-only |
| `today` | Morning heartbeat — staleness, deadlines, memory curation | user-only |
| `reconcile` | Tripwire scan for multi-session drift (read-only, proposes fixes) | model-invocable |
| `recover` | Find orphaned worktrees / stale branches, offer approval-gated cleanup | model-invocable |

The four lifecycle skills are `disable-model-invocation: true` — you time them, and they
cost zero ambient context. `reconcile` and `recover` stay model-invocable on purpose: the
scans are read-only, so auto-triggering on a "something feels off" moment is the feature.
Every action that changes files or git state is proposed and gated on your approval.

## Install

Run the Python 3 installer from this checkout. It includes a copy of
`docs/state-model.md` inside each selected skill so the guide travels with the
command. Resolve that reference relative to the installed skill directory.
Use the first example for one skill or the second for the whole set.

```bash
python3 install.py --dest your-project/.claude/skills start
python3 install.py --dest your-project/.claude/skills --state-dir your-project/state
```

Pass `--dry-run` to preview. For a user-wide install use `--dest ~/.claude/skills`.
The installer only touches the skills and state directories, so your `AGENTS.md` and
`CLAUDE.md` stay as they are. To upgrade, pull this checkout and run the same command
again. Skills you haven't edited are updated. If it finds one you have edited, it stops
before writing anything and lists the files. It recognizes older versions from this
checkout's git history, so upgrade from a full clone, not a zip or shallow clone. With `--state-dir` it
creates missing state files and preserves existing notes. Set that path explicitly
to match your project's configuration. By default it leaves state alone.

For a manual installation, copy each required `skills/<name>/` into the target
skills directory and copy `docs/state-model.md` into `<name>/docs/` there. Use
the templates in `templates/` for missing state files.

`current-log.md`, `heartbeat-log.md`, and the `sessions/*.md` logs are created
automatically on first write. Each session gets its own log file, so parallel sessions
don't conflict there when you merge. If your project has older one-file-per-day logs, keep
them: the skills still read them. Upgrade all the skills together, because an older
`/start` doesn't look for the new file names.

## Configuration

The skills read an optional `workspace.yaml` at the **project root**. When it's absent,
everything falls back to sensible defaults, so no config is required.

| Key | Default | Meaning |
|-----|---------|---------|
| `state_dir` | `state/` | Directory holding the state files |
| `sessions_dir` | `sessions/` | Directory holding session logs, one file per session |
| `task_files` | `TODO.md` | File (or list) scanned for deadlines and overdue items |
| `staleness.current_days` | `3` | Flag `current.md` when older than this |
| `staleness.weekly_days` | `5` | Flag `weekly-priorities.md` when older than this |
| `staleness.blockers_days` | `7` | Flag `blockers.md` when older than this |

See [`workspace.example.yaml`](workspace.example.yaml) for a copy-paste starting point and
[`docs/state-model.md`](docs/state-model.md) for the full model — the state files, the
`Last Updated` chain protocol, the decision-log schema, default-branch detection, and how
each skill behaves outside a git repository.

## Reviewing parallel work

For the committed part of a reconciliation, run the helper from the repository
being reviewed. Replace the example refs with two recorded tips.

```bash
python3 .claude/skills/reconcile/scripts/overlap.py refs/heads/topic-a refs/heads/topic-b
```

The JSON includes both commit IDs, their merge base and the shared paths. It
distinguishes identical edits, overlapping or disjoint ranges, structural changes
and unresolved cases. Exit 0 means the comparison ran. Check individual results,
including binary changes, and inspect staged, unstaged and untracked work separately.
Missing commits or ambiguous ancestry return 2. The helper never runs a merge.

## The validator

`scripts/validate_skill.py` (vendored from
[agent-skill-builder](https://github.com/conorbronsdon/agent-skill-builder)) machine-checks
every skill here against the skill-authoring standards — frontmatter, description budget,
argument wiring, tool-grant scoping, side effects on model-invocable skills, broken links,
body length. CI (`.github/workflows/test.yml`) runs it against `skills/*` on every push and
PR. Run it yourself:

```bash
python3 scripts/validate_skill.py --strict skills/*
```

CI treats warnings as failures for the six workspace skills. Add `--json` for
structured diagnostics. The runtime default is `claude-code`.

The local tests verify the normalized SHA-256 in [the manifest](.ssot.yaml)
offline. With `agent-skill-builder` and `context-drift` checked out alongside
this repository, compare the actual upstream file before updating the copy.

```bash
python3 ../context-drift/ssot_check.py vendor --diff
```

Review any differences in the builder first. Copy its script unchanged, update
the source commit comment and digest using `vendor --print-sha`, then rerun
`vendor`, strict validation and `python3 -m unittest discover -s tests`.


## Disclaimer

*This is an independent personal project, not affiliated with, sponsored by, or endorsed by any company. All views expressed are my own.*

## More from me

- [avoid-ai-writing](https://github.com/conorbronsdon/avoid-ai-writing): a skill that audits and rewrites text to remove AI writing patterns.
- [What I'm building](https://conorbronsdon.com/builds/?utm_source=github&utm_medium=referral&utm_campaign=repo-readme&utm_content=agent-workspace): agent skills, MCP servers and creator tools.
- [Chain of Thought](https://chainofthought.show/?utm_source=github&utm_medium=referral&utm_campaign=repo-readme&utm_content=agent-workspace): conversations with the people shipping AI systems.

## License

MIT — see [LICENSE](LICENSE).
