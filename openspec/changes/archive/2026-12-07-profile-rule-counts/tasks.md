## Changes

- [x] Count each listed profile's resolved rules: selectable ones from the profile index, hidden ones with one resolver.
- [x] Resolve the profile in `get_profile_details` and count its rules.
- [x] Leave `rule_count` unset in `ProfileDiscovery`'s methods, which the resolver and the index build use.
- [x] Describe `selections` and `rule_count` in the models and the API reference.
- [x] Unit tests with mocked resolution, and integration tests on the 26.04 CIS, openSUSE standard and 26.04 default profiles and the MCP tool.
- [x] Run the full suite, black, Ruff, mypy, and whitespace checks.
