## Why

Automatus installs the packages a test scenario names in its `# packages =` header before it runs any scenario. Since content `bfdbb86e97` it also sets aside a scenario whose package the test image's repositories lack. A scenario that installs a package in its own script gets neither. Where the package is missing, it fails in setup, and CI is red for every pull request that touches the rule. The UBI8 and SLE 15 jobs fail this way on `package_xorg-x11-server-common_removed`.

The server can't show any of this. `get_rule_details` lists the file names in a rule's own `tests/` directory. It leaves out template scenarios, doesn't expand them, and doesn't read headers. Finding the packages a set of rules needs in CI, or the scenarios that install packages they don't declare, means expanding scenarios by hand.

At content `dc3edec123`, 10,168 scenarios apply to ubuntu2604. 2,408 of them declare packages, and 1,626 of those name a package the product maps to another, such as `crontabs` to `cron`. 347 scenarios in 179 rules install a package their header doesn't name: 314 from the `package_removed` and `package_installed` templates, 18 from their `_guard_var` variants and 15 from rules' own tests. rhel9 (345 in 179 rules) and sle15 (345 in 178) are close.

## What changes

- A new tool, `get_scenario_packages`. For a product and a set of rules, given as rule IDs, a profile or a template, it returns the scenarios Automatus would load for each rule. Each scenario lists:
  - the packages its header names,
  - the packages Automatus installs for them, after the product's `platform_package_overrides`,
  - the packages its script installs itself, and those the header doesn't name.
- A summary of every package the selection makes Automatus install, with the rules that need it.
- `jinja_expansion.py` expands scenario files as well as YAML, with the same per-product environments.

## Non-goals

- Whether a product's repositories offer a package. That needs the test image, and the server has no package index.
- Packages a rule's remediation installs. That's the planned `list_profile_packages`, read from the built data stream.
- Running scenarios.

## Capabilities

### New capabilities

- `scenario-packages`: the packages test scenarios declare and install, per product.

### Modified capabilities

- `jinja2-rule-expansion`: test scenarios are expanded with the same environments as rules.

## Impact

- **Affected code**: new `core/discovery/scenarios.py` and `models/scenario.py`; `core/discovery/jinja_expansion.py`; `server/handlers/tools.py`; `docs/api_reference.md` and the README.
- **Cost**: a prototype that loads and expands every scenario of every rule for one product takes 9 to 12 s. The 165 rules of the two package templates take about 1 s for ubuntu2604.
