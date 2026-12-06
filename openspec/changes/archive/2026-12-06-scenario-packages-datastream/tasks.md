## Changes

- [x] Find the product's data stream and read rules, check types and bash fixes from it, cached by modification time and size.
- [x] Add the `datastream` option: `not_in_datastream`, the `# check =` filter, `fix_installs`, and the source and `changed_since_build`.
- [x] Update the models, the tool's schema and the summary line.
- [x] Unit tests with a hand-written data stream, integration tests on content master, and the reference test against Automatus's `xml_operations`.
- [x] Time the 26.04 and 24.04 data streams and record the numbers in the design.
- [x] Document the option in `docs/api_reference.md` and the README, using unslop.
- [x] Run the full suite, black, Ruff, mypy, and whitespace checks.
