## Why

`list_profiles` and `get_profile_details` gave `rule_count: 1` for both Ubuntu 26.04 CIS profiles. They counted the lines under `selections:`, and each profile has one, `cis_ubuntu2604:all:l1_server` or `cis_ubuntu2604:all:l1_workstation`, which resolves to 442 and 429 rules. A profile built from a control file looked nearly empty, while `search_rules(product=...)` and `get_rule_product_availability` already resolved the same profiles correctly through the profile index.

## What changes

- `rule_count` is the number of rules a profile selects once resolved, the way the build resolves it.
- `list_profiles` counts selectable profiles from the shared profile index and resolves hidden ones when they are listed. `get_profile_details` resolves its one profile.
- `selections` is described as the profile's selections as written.
- `ProfileDiscovery`'s own methods leave `rule_count` unset, since the profile resolver and the index build call them and counting there would recurse. The module functions the tools and resources use fill it in. `ProfileDetails.rule_count` becomes optional to allow that.
- `RuleDiscovery` gets `profile_rule_counts()` and `rules_in_profile()`, and its profile index build shares one resolver setup with them. The last two are the same code as on the `features` branch, so merging `fixes` into it doesn't conflict.

## Impact

- **Affected code**: `core/discovery/profiles.py`, `core/discovery/rules.py`, `models/profile.py`, `docs/api_reference.md`.
- **Cost**, at content `dc3edec123`: `get_profile_details` takes 0.3 s. The first `list_profiles` call in a session builds the profile index, about 10 s, unless another tool already has; later calls take 0.1 s, or 0.3 s with the 31 hidden profiles.
- **Results**: 26.04 `cis_level1_server` goes from 1 to 442 and `cis_level1_workstation` from 1 to 429; RHEL 9 `stig` from 2 to 481. Four profiles count 0, the `iec_62443_sl1` and `iec_62443_sl2` profiles of rhel9 and almalinux9, because the server can't find their control files. That's a separate problem.
