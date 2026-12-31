PACKAGE_NAME := degel_python_utils
SRC_DIR := src
TESTS_DIR := tests
# Every module, as degel_python_utils.log. pdoc must be given each one: the package's
# __all__ does not list them, so it would document only the package.
MODULES := $(subst /,.,$(patsubst $(SRC_DIR)/%.py,%,$(filter-out %/__init__.py,$(wildcard $(SRC_DIR)/$(PACKAGE_NAME)/*.py))))
# The oldest and newest Python this library supports (pyproject.toml's requires-python).
TEST_PYTHONS := 3.12 3.14

.DEFAULT_GOAL := help

# Show this help message
help:
	@echo "Usage: make [target]"
	@echo ""
	@echo "Targets:"
	@awk '/^[a-zA-Z\-\_0-9]+:/ { \
	    helpMessage = match(lastLine, /^# (.*)/); \
	    if (helpMessage) { \
	        helpCommand = $$1; sub(/:$$/, "", helpCommand); \
	        printf "  %-20s %s\n", helpCommand, substr(lastLine, RSTART + 2, RLENGTH - 2); \
	    } \
	} \
	{ lastLine = $$0 }' $(MAKEFILE_LIST)
	@echo ""
.PHONY: help


# Create the .venv from uv.lock (beads' git hook runs pre-commit from it)
install:
	uv sync --frozen
.PHONY: install


# Remove build products and caches
clean:
	rm -rf build dist docs .venv .pytest_cache .ruff_cache .mypy_cache
	find . -type d -name '__pycache__' -prune -exec rm -rf {} +
.PHONY: clean


# Ruff format check, ruff lint, mypy, pyright
lint:
	@lint_failed=0; \
	echo "ruff format..."; uv run ruff format --check $(SRC_DIR) $(TESTS_DIR) || lint_failed=1; \
	echo "ruff check..."; uv run ruff check $(SRC_DIR) $(TESTS_DIR) || lint_failed=1; \
	echo "mypy..."; uv run mypy || lint_failed=1; \
	echo "pyright..."; uv run pyright || lint_failed=1; \
	exit $$lint_failed
.PHONY: lint


# Reformat and apply ruff's safe fixes
format:
	uv run ruff format $(SRC_DIR) $(TESTS_DIR)
	uv run ruff check --fix $(SRC_DIR) $(TESTS_DIR)
.PHONY: format


# Run the tests on the project's Python
test:
	uv run pytest
.PHONY: test


# Run the tests on the oldest and newest supported Pythons
test-all:
	@set -e; for py in $(TEST_PYTHONS); do \
	    echo "Python $$py:"; \
	    uv run --isolated --python $$py pytest; \
	done
.PHONY: test-all


# List outdated dependencies
outdated:
	uv tree --outdated --depth 1
.PHONY: outdated


# Verify the changelog has an entry for the current version
verify-changelog:
	@VERSION=$$(uv version --short) && \
	if ! grep -q "\[v$$VERSION\]" CHANGELOG.md; then \
		echo "CHANGELOG.md does not contain the current version ($$VERSION)"; \
		exit 1; \
	fi
.PHONY: verify-changelog


# Verify no uncommitted changes
# (Refresh the index first: diff-index trusts its cached file timestamps, so a file that
# was only touched, not changed, would otherwise count as uncommitted.)
verify-all-committed:
	@git update-index -q --refresh; \
	if ! git diff-index --quiet HEAD --; then \
		echo "There are uncommitted changes in the working directory"; \
		exit 1; \
	fi
.PHONY: verify-all-committed


# Generate the API documentation into docs/ (Google-style docstrings)
document:
	VERSION=$$(uv version --short) && \
	uv run pdoc -d google -t pdoc-template --footer-text "Version $$VERSION" -o docs $(PACKAGE_NAME) $(MODULES)
.PHONY: document


# Build the wheel and sdist into dist/
build: verify-changelog verify-all-committed lint test-all
	rm -rf dist
	uv build
	uvx twine check dist/*
.PHONY: build


# Release: push the branch and a version tag (two pushes). GitHub Actions then
# publishes to PyPI and deploys the API docs to GitHub Pages.
# (.github/workflows/publish.yml checks the tag, lints, tests, builds and uploads,
# by trusted publishing: no PyPI token is stored here or on GitHub.)
publish: build
	git push origin
	VERSION=$$(uv version --short) && \
	git tag -a v$$VERSION -m "Release v$$VERSION" && \
	git push origin v$$VERSION
.PHONY: publish
