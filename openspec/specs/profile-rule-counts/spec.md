## ADDED Requirements

### Requirement: Resolved rule counts
`list_profiles`, `get_profile_details` and the `cac://profiles` resources SHALL give in `rule_count` the number of rules the profile selects once resolved as the build resolves it: control references expanded to the rules of the selected requirements, `extends` followed, `!rule` entries removed, and `filter_rules` applied. Selectable profiles in a listing SHALL be counted from the shared profile index. Hidden profiles in a listing, and the profile in a detail lookup, SHALL be resolved directly. `selections` SHALL keep the selections as the profile file writes them.

#### Scenario: Profile that selects a control reference
- **WHEN** `cis_level1_server` for `ubuntu2604` selects only `cis_ubuntu2604:all:l1_server`
- **THEN** its `rule_count` in `list_profiles` and `get_profile_details` is the number of rules that reference resolves to, not 1
- **AND** its `selections` is `["cis_ubuntu2604:all:l1_server"]`

#### Scenario: Profile that lists its rules
- **WHEN** `standard` for `opensuse` selects three rules by ID
- **THEN** its `rule_count` is 3

#### Scenario: Hidden profile
- **WHEN** `list_profiles` is called for `ubuntu2604` with `include_hidden` true
- **THEN** the hidden `default` profile's `rule_count` is the number of rules it resolves to
