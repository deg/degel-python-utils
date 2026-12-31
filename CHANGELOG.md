# Changelog

## [v2.1.1] - 2026-12-31

- [BUG-FIX] `mask_url_password`, and so the startup banner, hides a password that contains an
  unescaped `#`, `?` or `/`, one in a malformed URL, and every one in a list of URLs. 2.1.0
  showed them. When a password or a port is followed by a later `@`, as in
  `http://localhost:8080/@me`, everything up to that `@` is hidden, the host included if it
  is in between
- [BUG-FIX] `load_env_files`: `${VAR}` takes the environment's value before a file's, so
  overriding a variable from the shell also reaches the values built from it. Check any
  `${VAR}` whose name the shell sets too, such as `USER`: it now gets the shell's value
- [BUG-FIX] `redact_secrets` and `the_app_env.redact` leave words such as `risk-` and `task-`
  alone. 2.1.0 took the `sk-` in them for the start of an OpenAI or Anthropic key. In
  exchange, a key written directly after a word ending in a vowel, as in `valuesk-...`, is
  no longer recognized by its shape; one you register or pass in is still removed
- [BUG-FIX] `setup_logger` prints to stdout even if the logger already has a file handler
- The guides are corrected: which `.env` values need quotes, which loggers
  `set_global_log_level` changes, when an unset variable gives a warning, and which names
  can be imported from the package itself
- The README's block for coding agents names topics rather than functions, so that a pasted
  copy does not go stale. Replace yours: the old one recommended `redact_secrets` without
  saying that it must be given your secrets. The package overview now recommends
  `the_app_env.redact`
- The documentation site shows which version it describes

## [v2.1.0] - 2026-12-30

- The documentation site has a guide: a front page with a startup example, and a page for
  each module that opens with how to use it
- `register_env_var(..., default=...)`: an unset variable gives no warning, the startup
  banner shows its default marked `(default)`, and `get_env_var` returns it
- `register_env_var(..., refuse={...})` stops the program at startup when the value is one
  of those given, such as the sample key in an example env file (`RefusedSettingError`)
- The startup banner shows a variable set to the empty string as `(empty)`, not `(not set)`
- `atomic_write_text` and `atomic_write_bytes` save a file completely or not at all, so
  that a crash or a full disk cannot leave it cut short
- `safe_return_path` returns a path to send someone back to, as after signing in, or `/`
  if it could lead to another site (an open redirect)
- `static_url` builds a link to a static file with a hash of its content, so that browsers
  fetch a changed file at once
- Releases carry PEP 740 build provenance on PyPI, showing each file was built by this
  repository's release workflow

## [v2.0.0] - 2026-12-30

A clean break from 1.x. Projects on 1.x should stay there.

- [BREAKING] Remove read_data_table, write_data_table, the DegelUtilsError exception
  classes, append_to_filename and ComparisonFunction
- [BREAKING] Require Python 3.12 or later
- Drop the unused dependencies fastapi, uvicorn, requests, google-search-results,
  python-multipart and openpyxl
- Build with uv and hatchling; lint with ruff, mypy and pyright
- Releases are published by GitHub Actions with PyPI trusted publishing: no API token
- The API docs are built from each release by GitHub Actions and published to GitHub
  Pages, and now render Google-style docstring sections
- [BREAKING] Replace the logger: `degel_python_utils.log`, colorized by
  colorlog in place of blessings. `setup_logger(name)` no longer takes a level, adds a
  handler only once and does not propagate to the root logger; `AppLogger` replaces
  `DegelLogger`. New: `err_oneliner`, `set_global_log_level`, `LOG_FORMAT`.
  Removed: the `log_prefix` context variable and `one_line_exception`
- [BUG-FIX] A CRITICAL line is printed; 1.x raised RuntimeError without printing it
- [BUG-FIX] Each line is printed once, and other handlers see the record unchanged
- Importing the library changes no other logger: `setup_logger` makes its own logger an
  `AppLogger` (upgrading one created earlier in place) instead of setting the logger
  class for the whole process, so other libraries' loggers keep inheriting their level
- [BREAKING] Replace `appEnv` with a new registry, `the_app_env` (class `AppEnv`), in
  `degel_python_utils.env`. A variable registered while unset is still registered:
  `get_env_var` returns None for it. New: `get_env_var_or_default`, `get_startup_lines`,
  `redact`, and `load_env_files`, whose files the banner lists
- `register_env_var(..., required=True)` stops the program at startup when the variable
  is unset or empty (`MissingSettingError`), saying where it stands in the env files
- The registry sets up no handler at import. Its warnings and banner go to the logger
  given to `set_logger`, else through the application's logging, else to stdout
- The startup banner masks a secret as its first and last 2 characters and its length
  (`mask_secret`), and hides URL passwords (`mask_url_password`). `obscure_private` is gone
- `load_env_files`: layered `.env` files, lowest precedence first, with values already in
  the environment winning, `${VAR}` resolved against earlier files, and an optional
  `forbidden` guard against a setting in the wrong file. Also `describe_source` and
  `find_project_root`
- `redact_secrets` removes given secrets by value, then Google (`AIza`, and AI Studio's
  newer `AQ.`), OpenAI and Anthropic keys by pattern
- New dependency: python-dotenv

## [v1.0.2] - 2025-03-19

- [BUG-FIX] Advertise PEP 561 typing

## [v1.0.1] - 2025-03-19

- [BUG-FIX] Fix setupLogger to return correct type

## [v1.0.0] - 2025-03-18

- [BREAKING]: Remove patent support. It does not belong in this library

## [v0.2.0] - 2025-02-09

- Update dependencies

## [v0.1.12] - 2024-08-08

- Fix edge cases in parsing free-form patent numbers

## [v0.1.11] - 2024-08-05

- Fix missing dependency line in setup.cfg

## [v0.1.10] - 2024-08-05

- Add serpapi support for Google and Google Patent searches
- update dependencies

## [v0.1.9] - 2024-07-29

- Add patent fcns: parse_extended_patent_number, fetch_us_patent_grant_from_pclient
- Add many more pre-commit checks

## [v0.1.8] - 2024-07-28

- Try again (add wheel and missing __init__.py files)

## [v0.1.7] - 2024-07-25

- More attempts to fix publication

## [v0.1.6] - 2024-07-25

- Fix missing publication manifest

## [v0.1.5] - 2024-07-25

- Improved USPTO API interface

## [v0.1.4] - 2024-07-15

- More library tooling
- `make help`
- First patent support code
- read-data-table: Read xlsx or csv files and streams
- initial error class hierarchy
- append-to-filename fcn to add to name before extension

## [v0.1.3] - 2024-07-11

- Fixes to tooling

## [v0.1.2] - 2024-07-10

- Add env-var management
- Auto-generate docs

## [v0.1.1] - 2024-07-09

- Add a couple of utils, mostly to test worflows

## [v0.1.0] - 2024-07-09

- Initial release
