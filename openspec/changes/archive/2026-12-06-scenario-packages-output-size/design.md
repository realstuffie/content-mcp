## Decisions

### 1. Leave out rules with nothing to show

**Choice:** a rule is listed when it has a scenario entry, a non-empty `fix_installs` or a `check_mismatch` above zero. Its counts alone don't list it. The count of the rest is `rules_without_packages`, so a caller can tell a short result from a small selection. `include_all` keeps its meaning, every scenario that applies, and now also lists every rule.

**Measured:** leaving these rules out takes the 26.04 profile from 199 KB to 128 KB and the RHEL 9 STIG profile from 448 KB to 390 KB.

### 2. Group scenarios with identical package lists

**Choice:** the key is the scenario's source and its four lists, `packages`, `installs`, `script_installs` and `undeclared`. Scenarios from the rule and from the template never share an entry, and a rule whose scenarios differ keeps separate entries. Names in an entry are sorted, and entries are sorted by their first name. The summary line still counts scenarios.

**Measured:** with grouping as well, the two profiles are 79 KB and 177 KB.

**Alternative considered:** JSON without indentation. With both changes it would bring the profiles to 49 KB and 114 KB, but every other tool in the server returns indented JSON, and the two changes already cut 60 to 70 percent.

### 3. Changes since the build cover every selected rule

`changed_since_build` was the returned rules with changes. With rules left out of `rules`, that would hide a changed rule that has nothing to show, so it now covers every selected rule in the data stream.

## Testing

- Integration tests: a rule whose two scenarios declare `crontabs` has one entry; in every `package_removed` rule on 26.04, entries differ, names and entries are sorted, and the names cover `scenario_count`; a rule without packages is counted in `rules_without_packages` and listed with `include_all`.
- The comparison with Automatus's loader expands entries back into scenarios, so it still checks each one.
