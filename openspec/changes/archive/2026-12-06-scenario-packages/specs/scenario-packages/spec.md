## ADDED Requirements

### Requirement: Scenarios loaded as Automatus loads them
`get_scenario_packages` SHALL return, for each selected rule, the test scenarios Automatus loads for the product. These are the rule's own `.sh` scenarios, plus the template's scenarios that the rule's `tests/test_config.yml` allows and that the rule has no file of the same name for. Scenarios SHALL be expanded with the product's variables, `cmake_build_type` set to `Debug`, `SSG_TEST_SUITE_ENV` set to true, and the rule's ID, title and product. Template scenarios SHALL also get the template's variables after its `template.py`. Each scenario SHALL say whether it came from the rule or the template.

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
By default, only scenarios with `packages` or `script_installs` SHALL be listed, and each rule SHALL report its number of scenarios. With `include_all` set to true, every scenario that applies SHALL be listed.

#### Scenario: Rule without packages
- **WHEN** a selected rule's scenarios declare and install no packages and `include_all` isn't set
- **THEN** the rule is returned with its scenario count and no scenarios
