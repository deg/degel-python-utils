# CLAUDE.md — degel-python-utils

Shared Python utilities library, published to PyPI. Package `degel_python_utils`,
src layout under `src/`. Tooling as in David's current projects: **uv** (`pyproject.toml`,
`uv.lock`), hatchling, ruff, mypy strict, pyright strict, pytest. Python 3.12 or later.

Version 2 is a clean break from 1.x: projects written against 1.x stay on it, so v2
carries no compatibility layer.

This repository is public, and so are its beads once pushed. Code, comments, docs,
commit messages and bead text never name the projects or companies that use the
library: notes about one of them go in that project's own tracker.

## Modules

- `log.py`: the logger (colorlog, MINOR and MAJOR levels).
- `env.py`: the environment registry `the_app_env`, with its startup banner.
- `env_files.py`: layered `.env` loading. The file list is lowest precedence first and has
  no default, on purpose: applications load different files, and a hidden order can
  point an app at the wrong database.
- `files.py`: `atomic_write_text` and `atomic_write_bytes`.
- `masking.py`: `mask_secret`, `mask_url_password`, `redact_secrets` (by value, then by
  key pattern).
- `web.py`: `safe_return_path`, `static_url`. Standard library only, no web framework.

The docs site is built from the docstrings: the package's is the front page, and each
module's is a usage guide that opens its page. Update the guide with the code. Each module's
`__all__` sets the order its page shows, most useful first, so it is not sorted.

Code that belongs to one application stays in that application; the library takes
parameters instead.

## Make targets (verified against the Makefile)
```
make install    make lint     make format   make test     make test-all
make clean      make outdated make document make build    make publish
```

- `make lint` runs ruff format --check, ruff check, mypy and pyright.
- `make test-all` runs the tests on Python 3.12 and 3.14, the oldest and newest supported.
- `make build` runs verify-changelog, verify-all-committed, lint and test-all first, so it
  refuses to proceed unless `CHANGELOG.md` has the current version and the tree is fully
  committed: update the changelog as part of the change, not after.
- `make publish` does not upload: it pushes the branch and a `vX.Y.Z` tag, and
  `.github/workflows/publish.yml` uploads to PyPI by trusted publishing, then deploys the
  API docs to GitHub Pages. There is no PyPI token to use or look for, and no gh-pages
  branch to push.
- The upload waits for David's approval: he is the required reviewer of the `pypi`
  environment on GitHub. So the question before `make publish` names three things: pushing
  `main`, pushing the tag, and approving the PyPI upload. If his yes covers the approval,
  wait for that run's "Check and build" job to pass, then approve that run alone:

  ```bash
  gh api --method POST repos/deg/degel-python-utils/actions/runs/<run id>/pending_deployments \
    -F "environment_ids[]=$(gh api repos/deg/degel-python-utils/environments/pypi --jq .id)" \
    -f state=approved -f comment="Approved by David in the Claude Code session"
  ```

  If it does not, do not approve: give him the run's link and say that it waits for him.
- Commits run pre-commit through beads' git hook (`.beads/hooks/pre-commit`), and
  pre-commit runs `make lint` if a Python file is staged: after a change to anything else,
  run it yourself. Do not run `pre-commit install`: git's `core.hooksPath` points at
  `.beads/hooks`. A new clone has no hook until that is set (see the README).


<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:1105d646 -->
## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for persistent knowledge — do NOT use MEMORY.md files

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md for details and anti-patterns.

## Agent Context Profiles

The managed Beads block is task-tracking guidance, not permission to override repository, user, or orchestrator instructions.

- **Conservative (default)**: Use `bd` for task tracking. Do not run git commits, git pushes, or Dolt remote sync unless explicitly asked. At handoff, report changed files, validation, and suggested next commands.
- **Minimal**: Keep tool instruction files as pointers to `bd prime`; use the same conservative git policy unless active instructions say otherwise.
- **Team-maintainer**: Only when the repository explicitly opts in, agents may close beads, run quality gates, commit, and push as part of session close. A current "do not commit" or "do not push" instruction still wins.

## Session Completion

This protocol applies when ending a Beads implementation workflow. It is subordinate to explicit user, repository, and orchestrator instructions.

1. **File issues for remaining work** - Create beads for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **Handle git/sync by active profile**:
   ```bash
   # Conservative/minimal/default: report status and proposed commands; wait for approval.
   git status

   # Team-maintainer opt-in only, unless current instructions forbid it:
   git pull --rebase
   git push
   git status
   ```
5. **Hand off** - Summarize changes, validation, issue status, and any blocked sync/commit/push step

**Critical rules:**
- Explicit user or orchestrator instructions override this Beads block.
- Do not commit or push without clear authority from the active profile or the current user request.
- If a required sync or push is blocked, stop and report the exact command and error.
<!-- END BEADS INTEGRATION -->
