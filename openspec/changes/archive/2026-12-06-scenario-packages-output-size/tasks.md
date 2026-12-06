## Changes

- [x] Leave rules with nothing to show out of `rules` and count them in `rules_without_packages`.
- [x] Group a rule's scenarios by source and package lists, with `names`.
- [x] Cover every selected rule in the data stream in `changed_since_build`.
- [x] Update the summary line, the API reference type and example, and the spec, using unslop.
- [x] Update the tests that read `name`, and add tests for grouping and leaving rules out.
- [x] Run the full suite, black, Ruff, mypy, and whitespace checks.
