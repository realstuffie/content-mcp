## MODIFIED Requirements

### Requirement: Output size
By default, only scenarios with `packages` or `script_installs` SHALL be listed, and `rules` SHALL hold only the rules that have scenarios listed, a non-empty `fix_installs` or a `check_mismatch`. The other selected rules SHALL be counted in `rules_without_packages`. Each listed rule SHALL report its number of scenarios that apply. With `include_all` set to true, every selected rule and every scenario that applies SHALL be listed.

#### Scenario: Rule without packages
- **WHEN** `account_unique_name` is selected for `ubuntu2604`, its scenarios declare and install no packages, and `include_all` isn't set
- **THEN** it isn't in `rules` and `rules_without_packages` counts it

#### Scenario: Every rule
- **WHEN** the same rule is selected with `include_all`
- **THEN** it is in `rules` with every scenario that applies

## ADDED Requirements

### Requirement: Grouped scenarios
A rule's scenarios with the same source and the same `packages`, `installs`, `script_installs` and `undeclared` SHALL be returned as one entry, whose `names` lists their file names, sorted. A rule's entries SHALL be sorted by their first name, and the summary line SHALL count scenarios, not entries.

#### Scenario: Scenarios that declare the same package
- **WHEN** `file_cron_deny_not_exist` is selected for `ubuntu2604` and both its scenarios declare `crontabs`
- **THEN** it has one entry, with `names` `["dne.pass.sh", "exists.fail.sh"]`
