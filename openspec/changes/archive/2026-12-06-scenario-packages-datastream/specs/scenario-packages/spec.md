## ADDED Requirements

### Requirement: Data stream option
`get_scenario_packages` SHALL take an optional `datastream` boolean, false by default. When it is true, the tool SHALL read the product's data stream from `build/ssg-<product>-ds.xml`, or `build/<product>/ssg-<product>-ds.xml`, in the content repository. When neither exists, the tool SHALL return an error that names the path. The result SHALL give the data stream's path relative to the repository and its modification time. When `datastream` is false, the tool SHALL NOT read a data stream and SHALL return the same results as before this option.

#### Scenario: No built data stream
- **WHEN** `datastream` is true and the content repository has no data stream for `rhel9`
- **THEN** the tool returns an error that names `build/ssg-rhel9-ds.xml`

### Requirement: Rules outside the data stream
With `datastream` true, selected rules that the data stream doesn't contain SHALL be listed in `not_in_datastream`, sorted, and SHALL NOT be loaded or listed in `rules`.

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
