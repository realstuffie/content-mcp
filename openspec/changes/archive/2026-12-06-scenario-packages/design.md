## Context

Automatus loads a rule's scenarios in the content tree's `tests/ssg_test_suite/rule.py` and `common.py`. For a product it:

1. Loads the product's variables and sets `cmake_build_type` to `Debug` and `SSG_TEST_SUITE_ENV` to true. Macros check the second, for example to remove packages with `rpm -e --nodeps`.
2. Loads `rule.yml` with `ssg.build_yaml.Rule.from_yaml()` and calls `normalize(product)`, which picks product overrides such as `pkgname@ubuntu2604`.
3. Takes the template's scenarios from `shared/templates/<template>/tests/`, keeps those the rule's `tests/test_config.yml` allows (`ssg.utils.select_templated_tests()`), and drops those the rule's own `tests/` directory has a file of the same name for.
4. Runs the template's `template.py` on the rule's vars for the `tests` language and adds `_rule_id`. It expands each template scenario with the product's variables, `rule_id`, `rule_title`, `products` and the template's variables. It expands the rule's own scenarios with the same variables, minus the template's.
5. Reads each header with `^# <name> = (.*)$`, the first match, split on commas. It sets aside a scenario whose `# platform =` doesn't match the product.
6. Installs the `# packages =` names of every scenario, replacing each with the product's `platform_package_overrides` entry when that entry isn't empty.

## Decisions

### 1. Repeat Automatus's steps with ssg functions

**Choice:** `core/discovery/scenarios.py` follows the six steps with the `ssg` functions Automatus calls: `Rule.from_yaml()`, `normalize()`, `select_templated_tests()`, `Template.load_template()` and `preprocess()`, and `is_applicable_for_product()`. The product variables come from `load_product_variables()`, which rule discovery already uses.

**Alternative considered:** import `tests/ssg_test_suite/common.py` from the content tree. Its results are Automatus's by definition. But it's test-suite code, not part of `ssg`. It needs the content's `tests/` directory on `sys.path`, and it expands through `ssg.jinja`'s single environment, which the server replaced with one per set of variables. An integration test uses it as the reference instead.

### 2. Expand scenarios through jinja_expansion.py

**Choice:** a new `expand_file(ssg_jinja, path, substitutions)` returns the expanded text from `ssg.jinja.process_file()`. It uses the same environment selection, bytecode cache and template-cache switch as `expand_yaml()`, so scenarios read current files the way rules do.

### 3. Headers as Automatus reads them

**Choice:** `packages` is the first `# packages =` line after expansion, split on commas and stripped. `installs` maps each name through `platform_package_overrides` the way Automatus does. Scenarios whose `# platform =` doesn't match the product aren't listed, and each rule reports how many were left out.

### 4. Script installs are a heuristic

**Choice:** `script_installs` reads the expanded script line by line, joining lines that end in `\`, and splits each line into commands at `||`, `&&`, `;`, `|`, `(`, `)`, `$(`, backquotes, `then`, `do` and `else`. A command counts when its first word, after any variable assignments such as `DEBIAN_FRONTEND=noninteractive`, is `dnf`, `yum`, `apt-get`, `apt` or `zypper`, and its first word that isn't an option is `install`, or `in` for zypper. Its arguments end at a redirect or a comment. Options and the values of options such as `-o` and `--setopt` are skipped, and so are arguments containing `=`, `$` or `/`, which are settings, shell variables and file paths. Module and group installs don't count. `undeclared` lists the script installs that are neither a header name nor a mapped name.

**Limits:** packages named by shell variables, installs in files a scenario sources, and installs by other tools such as `pip` or `rpm -i` aren't found. A command in a branch the scenario never takes still counts. The tool description says these fields come from parsing commands.

### 5. Selection

**Choice:** exactly one of `rule_ids`, `profile_id` or `template`. A profile resolves with the same `ProfileRuleResolver` as the profile index, through a new `RuleDiscovery.rules_in_profile()`, which resolves hidden profiles too. A template selects the rules whose `template.name`, loaded for the product, is that template. Some rules pick their template with Jinja2: `package_nftables_removed` uses `package_removed_guard_var` on sle12 and sle15 and `package_removed` on other products. So the candidates are the rules whose `rule.yml` names the template in any branch, and a candidate is kept when it uses the template for the product. Rule IDs that don't exist go in `unknown_rules`. A rule that fails to load, or a scenario that fails to expand, goes in `errors` with its message, and the other rules are still returned.

### 6. Output size

**Choice:** by default only scenarios with `packages` or `script_installs` are listed, and each rule reports its number of scenarios. `include_all: true` lists every scenario that applies. A profile of about 300 rules has about 1,500 scenarios.

### 7. No cache in the first version

Rule loading and expansion already read current files. Times at content `dc3edec123`:

| Selection | Rules | Time |
|---|---|---|
| Template `package_removed`, ubuntu2604 | 85 | 1.1 s |
| Template `service_disabled`, rhel9 | 56 | 1.4 s |
| Profile `cis_level1_server`, ubuntu2604 | 442 | 7.0 s |
| Every rule, ubuntu2604, rhel9 or sle15 | 2140 | 24 s |

Each expansion checks whether the macro and product files changed, which takes about half of the whole-product time. A cache keyed on the content state can come later if calls are slow.

## Risks / Trade-offs

- **Automatus changes how it loads scenarios**, and the tool drifts from what CI does. The reference test against `tests/ssg_test_suite/common.py` catches this, since CI runs against content master.
- **`script_installs` misses some installs** and can count a command that never runs. Its description says it's parsed.
- **Scenarios expand with the test-suite flags**, so macro output differs from the build's. That's intended: it's what Automatus runs.
- **Automatus also drops scenarios whose `# check =` names a check type the rule's data stream lacks**, such as `sce`. The server reads source files, not a data stream, so it doesn't apply that header.
- **Automatus makes its one Jinja2 environment from the variables of the first file it expands**, so later files' macros see that file's rule and template variables. The server makes the environment from the product's variables and passes each file's own variables with the file. Headers come out the same, as the reference test shows.

## Testing

- Unit tests for header parsing (spacing, commas, a missing header), the override mapping (an empty override keeps the name), and script-install parsing: macro output for `dnf`, `apt-get` and `zypper`, `||` chains, `-o` values, module installs and `$` arguments.
- Integration tests on content master:
  - `service_avahi-daemon_disabled` on rhel9: `service_disabled.pass.sh` declares `avahi`.
  - `file_cron_deny_not_exist` on ubuntu2604: the header names `crontabs`, and Automatus installs `cron`.
  - `package_openssh-server_installed`: its `test_config.yml` denies two template scenarios, so only `package-installed.pass.sh` loads.
  - `firewall_single_service_active` on ubuntu2604: the scripts install `iptables`, `nftables` and `ufw` without a header.
  - Reference: for the `package_installed`, `package_removed` and `service_disabled` templates on ubuntu2604 and rhel9, every rule's scenario names, installed packages and platform results equal what Automatus's `common.py` and `Scenario` give. Skipped when those modules can't be imported. Removing the override mapping, or the `test_config.yml` filter, makes it fail.
