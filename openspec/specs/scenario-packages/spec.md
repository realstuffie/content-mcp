## ADDED Requirements

### Requirement: Scenarios loaded as Automatus loads them
`get_scenario_packages` SHALL return, for each selected rule, the test scenarios Automatus loads for the product. These are the rule's own `.sh` scenarios, plus the template's scenarios that the rule's `tests/test_config.yml` allows and that the rule has no file of the same name for. Scenarios SHALL be expanded with the product's variables, `cmake_build_type` set to `Debug`, `SSG_TEST_SUITE_ENV` set to true, and the rule's ID, title and product. Template scenarios SHALL also get the template's variables after its `template.py`. Each scenario SHALL say whether it came from the rule or the template. Without `datastream`, the `# check =` header SHALL NOT be applied, since the rule's check types come from the data stream (see Check types).

#### Scenario: Template scenarios a rule denies
- **WHEN** `package_openssh-server_installed` is selected and its `test_config.yml` denies `package-removed.fail.sh` and `package-installed-removed.fail.sh`
- **THEN** the only scenario returned for it is `package-installed.pass.sh`, from the template

#### Scenario: Rule's own file replaces the template's
- **WHEN** `package_bind_removed` is selected and has its own `package-installed.fail.sh`
- **THEN** that scenario is returned once, from the rule

### Requirement: Scenarios that don't apply
A scenario whose `# platform =` header doesn't apply to the product SHALL NOT be listed. Each rule SHALL report how many scenarios were left out this way.

#### Scenario: Scenario for another platform
- **WHEN** a selected rule has a scenario with `# platform = multi_platform_ubuntu` and the product is `rhel9`
- **THEN** the scenario isn't listed and the rule's count of left-out scenarios includes it

### Requirement: Declared packages
Each scenario SHALL list `packages`, the names in its first `# packages =` line after expansion, split on commas and stripped. It SHALL list `installs`, each of those names replaced by the product's `platform_package_overrides` entry when that entry isn't empty.

#### Scenario: Name the product maps
- **WHEN** `file_cron_deny_not_exist` is selected for `ubuntu2604` and its scenarios declare `crontabs`
- **THEN** `packages` is `["crontabs"]` and `installs` is `["cron"]`

#### Scenario: Template scenario header
- **WHEN** `service_avahi-daemon_disabled` is selected for `rhel9`
- **THEN** `service_disabled.pass.sh` lists `avahi` in `packages` and in `installs`

### Requirement: Packages a script installs
Each scenario SHALL list `script_installs`, the packages that `dnf`, `yum`, `apt-get`, `apt` or `zypper` install commands in the expanded script name. It SHALL list `undeclared`, those of them in neither `packages` nor `installs`. Options, option values, arguments containing `=`, `$` or `/`, and module and group installs SHALL NOT be listed. The tool description SHALL say these two fields come from parsing commands.

#### Scenario: Script installs without a header
- **WHEN** `firewall_single_service_active` is selected for `ubuntu2604` and its scenarios install `iptables`, `nftables` and `ufw` without a header
- **THEN** each of them lists the three packages in `script_installs` and in `undeclared`

#### Scenario: Macro output
- **WHEN** a scenario calls `bash_package_install("aide")` and is expanded for `ubuntu2604`
- **THEN** `script_installs` is `["aide"]`, without the `-o DPkg::Lock::Timeout=60` option or its value

### Requirement: Rule selection
The tool SHALL take a `product` and exactly one of `rule_ids`, `profile_id` or `template`. A profile SHALL select the rules it resolves to for the product, including hidden profiles. A template SHALL select the rules whose `template.name`, loaded for the product, is that template. Rule IDs that don't exist SHALL be returned in `unknown_rules`. A rule that fails to load, or a scenario that fails to expand, SHALL be reported in `errors` with its message, and the other rules SHALL still be returned. An unknown product, or no selector, or more than one, SHALL be a tool error.

#### Scenario: Two selectors
- **WHEN** `rule_ids` and `template` are both given
- **THEN** the tool returns an error that names the three selectors

#### Scenario: Template a rule picks with Jinja2
- **WHEN** `package_nftables_removed` uses `package_removed_guard_var` on `sle15` and `package_removed` on other products
- **THEN** `template: "package_removed_guard_var"` selects it for `sle15` but not for `ubuntu2604`, and `template: "package_removed"` selects it for `ubuntu2604` but not for `sle15`

#### Scenario: Unknown rule
- **WHEN** `rule_ids` is `["package_aide_installed", "no_such_rule"]`
- **THEN** `package_aide_installed` is returned and `unknown_rules` is `["no_such_rule"]`

### Requirement: Package summary
The result SHALL list each name in the `installs` of the returned scenarios once, sorted by name, with the rules whose scenarios install it.

#### Scenario: Package two rules need
- **WHEN** `file_cron_deny_not_exist` and `file_permissions_cron_allow` are selected for `ubuntu2604` and both declare `crontabs`
- **THEN** the summary lists `cron` once, with both rules

### Requirement: Output size
By default, only scenarios with `packages` or `script_installs` SHALL be listed, and `rules` SHALL hold only the rules that have scenarios listed, a non-empty `fix_installs` or a `check_mismatch`. The other selected rules SHALL be counted in `rules_without_packages`. Each listed rule SHALL report its number of scenarios that apply. With `include_all` set to true, every selected rule and every scenario that applies SHALL be listed.

#### Scenario: Rule without packages
- **WHEN** `account_unique_name` is selected for `ubuntu2604`, its scenarios declare and install no packages, and `include_all` isn't set
- **THEN** it isn't in `rules` and `rules_without_packages` counts it

#### Scenario: Every rule
- **WHEN** the same rule is selected with `include_all`
- **THEN** it is in `rules` with every scenario that applies

### Requirement: Grouped scenarios
A rule's scenarios with the same source and the same `packages`, `installs`, `script_installs` and `undeclared` SHALL be returned as one entry, whose `names` lists their file names, sorted. A rule's entries SHALL be sorted by their first name, and the summary line SHALL count scenarios, not entries.

#### Scenario: Scenarios that declare the same package
- **WHEN** `file_cron_deny_not_exist` is selected for `ubuntu2604` and both its scenarios declare `crontabs`
- **THEN** it has one entry, with `names` `["dne.pass.sh", "exists.fail.sh"]`

### Requirement: Data stream option
`get_scenario_packages` SHALL take an optional `datastream` boolean, false by default. When it is true, the tool SHALL read the product's data stream from `build/ssg-<product>-ds.xml`, or `build/<product>/ssg-<product>-ds.xml`, in the content repository. When neither exists, the tool SHALL return an error that names the path. The result SHALL give the data stream's path relative to the repository and its modification time, in UTC and in the time zone the server detects, with that zone's UTC offset at the time and its name. The offset SHALL NOT be fixed in the code. When `datastream` is false, the tool SHALL NOT read a data stream and SHALL return the same results as before this option.

#### Scenario: No built data stream
- **WHEN** `datastream` is true and the content repository has no data stream for `rhel9`
- **THEN** the tool returns an error that names `build/ssg-rhel9-ds.xml`

### Requirement: Rules outside the data stream
With `datastream` true, selected rules that the data stream doesn't contain SHALL be listed in `not_in_datastream`, sorted. Their scenarios SHALL NOT be read, and they SHALL NOT be listed in `rules`. With `template`, such a rule MAY be loaded only to tell whether it uses the template for the product.

#### Scenario: Rule no profile selects
- **WHEN** `package_rsh-server_removed` is selected for `ubuntu2604` with `datastream` true, and the 26.04 data stream doesn't contain it
- **THEN** it is listed in `not_in_datastream` and not in `rules`

### Requirement: Check types
With `datastream` true, a scenario whose `# check =` values include neither `any` nor a check type the rule has in the data stream SHALL NOT be listed, and its packages SHALL NOT be in the summary. Each rule SHALL count these scenarios in `check_mismatch`. Check types SHALL be `oval` and `sce`, from each `xccdf:check` element's system; other systems SHALL be ignored.

#### Scenario: SCE scenario for a rule with only OVAL
- **WHEN** a scenario declares `# check = sce` and the rule has only an OVAL check in the data stream
- **THEN** the scenario isn't listed and the rule's `check_mismatch` is 1

### Requirement: Packages a fix installs
With `datastream` true, each rule SHALL list `fix_installs`: the packages named by install commands in its bash fix in the data stream, read the same way as `script_installs`. A rule without a bash fix SHALL have an empty list.

#### Scenario: Package rule's fix
- **WHEN** `package_aide_installed` is selected for `ubuntu2604` with `datastream` true
- **THEN** its `fix_installs` is `["aide"]`

### Requirement: Changes after the build
With `datastream` true, the result SHALL list in `changed_since_build` the selected rules in the data stream whose rule directory holds a file, outside its `tests` directory, modified after the data stream.

#### Scenario: Rule edited after the build
- **WHEN** a selected rule's `rule.yml` is modified after the data stream was built
- **THEN** the rule is listed in `changed_since_build`
