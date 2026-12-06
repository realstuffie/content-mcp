## Why

`get_scenario_packages` reads source files, so it can't answer three things a CI run depends on.

- **Which rules CI tests.** Automatus only tests rules in the product's data stream, and Ubuntu and Debian data streams only hold rules some profile selects. With `rule_ids` or `template` the tool also lists rules CI never runs on that product. `package_rsh-server_removed`, for example, isn't in the 26.04 data stream.
- **`# check =`.** Automatus drops a scenario whose check type the rule doesn't have in the data stream. Six scenarios in content ask for `sce`, and whether the rule has an SCE check depends on the build.
- **Packages a fix installs.** A fail scenario runs the rule's fix, and a fix that installs a missing package fails, header or not. `package_installed`'s `package-removed.fail.sh` declares nothing, so today the tool shows nothing for it. In the 26.04 data stream built on 2026-11-23, 13 of 417 bash fixes install a package.

## What changes

- A `datastream` option on `get_scenario_packages`. With it, the tool reads `build/ssg-<product>-ds.xml` from the content repository and:
  - lists selected rules the data stream doesn't hold in `not_in_datastream`, and doesn't load them,
  - leaves out scenarios whose `# check =` the rule's checks don't match, and counts them per rule,
  - lists the packages each rule's bash fix installs in `fix_installs`,
  - reports the data stream's path and build time, and lists the selected rules whose files changed after the build in `changed_since_build`.
- Without the option, results don't change.

## Non-goals

- Ansible fixes. They name packages in tasks, not shell commands, and need their own parser.
- Building the data stream, or finding one outside the content repository's `build` directory.
- Rule, template or macro changes that make a data stream stale without touching the rule's own directory.

## Capabilities

### Modified capabilities

- `scenario-packages`: an option to read the product's built data stream.

## Impact

- **Affected code**: `core/discovery/build_artifacts.py` (finding and reading the data stream), `core/discovery/scenarios.py`, `models/scenario.py`, `server/handlers/tools.py`, `docs/api_reference.md`.
- **Cost**: reading the 26.04 data stream (6.9 MB, 444 rules) takes about 0.1 s. The result is kept until the file changes.
