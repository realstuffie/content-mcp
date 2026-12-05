## Changes

- [x] Add `expand_file()` to `jinja_expansion.py`, sharing environments with `expand_yaml()`.
- [x] Load a rule's scenarios for a product the way Automatus does, in `core/discovery/scenarios.py`.
- [x] Parse headers, map names through `platform_package_overrides`, and parse script installs.
- [x] Select rules by IDs, profile or template. Report unknown rules and per-rule errors.
- [x] Add the models and the `get_scenario_packages` tool.
- [x] Unit and integration tests, including the reference test against `tests/ssg_test_suite/common.py`.
- [x] Time a whole product, a profile and a template, and record the numbers in the design.
- [x] Document the tool in `docs/api_reference.md` and the README, using unslop.
- [x] Run the full suite, black, Ruff, mypy, and whitespace checks.
