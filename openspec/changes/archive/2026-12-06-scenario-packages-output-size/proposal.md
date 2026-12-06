## Why

`get_scenario_packages` is called by AI assistants, and a whole profile came back as 199 KB of JSON for 26.04 `cis_level1_server` and 448 KB for RHEL 9 `stig`. Most of it said nothing: 323 of the 442 rules in the 26.04 profile were listed with no scenarios, and in the STIG profile audit rules repeated the same `packages: ["audit"]` entry for a dozen scenarios each.

## What changes

- Rules with no scenarios listed, no `fix_installs` and no `check_mismatch` are left out of `rules` and counted in a new `rules_without_packages`. `include_all` lists every rule and every scenario that applies, as before.
- A rule's scenarios with the same source and package lists share one entry. The entry's `names` replaces each scenario's `name`.
- `changed_since_build` covers every selected rule in the data stream, not only those listed, so leaving a rule out doesn't hide a change.

## Impact

- **Response format**: `scenarios[].name` becomes `scenarios[].names`, and `rules_without_packages` is added. No client outside this branch uses the tool yet.
- **Size** at content `dc3edec123`: 26.04 `cis_level1_server` goes from 199 KB to 79 KB, RHEL 9 `stig` from 448 KB to 177 KB. Template and rule ID calls change little.
- **Affected code**: `models/scenario.py`, `core/discovery/scenarios.py`, `server/handlers/tools.py`, `docs/api_reference.md`, the tests.
