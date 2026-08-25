# CLAUDE.md — degel-python-utils

Shared Python utilities library, published to PyPI. Package `degel_python_utils`,
src layout under `src/`. Dependency management: **pipenv** (`Pipfile`), not uv.

## Make targets (verified against the Makefile)
```
make install    make lint     make test     make clean    make outdated
make document   make build    # build runs verify-changelog, verify-all-committed, lint, test
```

`make build` refuses to proceed unless `CHANGELOG.md` is updated and the tree is fully
committed — update the changelog as part of the change, not after.
