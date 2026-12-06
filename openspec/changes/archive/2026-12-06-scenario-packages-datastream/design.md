## Context

Automatus gets three things from the data stream it's given, in the content tree's `tests/ssg_test_suite`:

1. The rules to test: `get_all_rules_in_benchmark()`. A requested rule outside the data stream is skipped with a warning.
2. Each rule's check types: `find_checks_in_rule()` maps each `xccdf:check` element's `system` to `oval` or `sce` and ignores others, such as OCIL. `Scenario.matches_check()` keeps a scenario when its `# check =` values include `any`, the default, or one of those types.
3. The rule's fix: `find_fix_in_benchmark()` takes the `xccdf:fix` element whose `system` is `urn:xccdf:fix:script:sh` for bash. A fail scenario runs it after the initial scan.

The data stream is built from content at one point in time. The source files may have changed since.

## Decisions

### 1. Opt-in

**Choice:** `datastream: true` reads the data stream; the default doesn't. A missing data stream is a tool error that names the path it looked for. A stale data stream changes results, so it's only used when asked for.

### 2. Finding and reading it

**Choice:** the path is `build/ssg-<product>-ds.xml`, or `build/<product>/ssg-<product>-ds.xml`, in the content repository, the same places `get_datastream_info` looks. A reader in `build_artifacts.py` walks the file once with `iterparse` and keeps, for each XCCDF 1.2 `Rule`, its ID without the `xccdf_org.ssgproject.content_rule_` prefix, its check types, and its bash fix text. The fix text joins the element's text with its children's, since `xccdf:sub` elements split it. The check and fix system URIs are the values of `ssg.constants`' `oval_namespace`, `SCE_SYSTEM` and `bash_system`, written out so the reader works without the ssg modules; the reference test compares the reader with Automatus, which uses the constants. The result is kept per path and dropped when the file's modification time or size changes.

| Data stream | Size | Rules | First read | Kept |
|---|---|---|---|---|
| ubuntu2604, built 2026-11-23 | 6.9 MB | 444 | 75 ms | 0.02 ms |
| ubuntu2404, built 2026-11-23 | 13.0 MB | 648 | 122 ms | 0.02 ms |

### 3. What changes in the result

**Choice:**
- Selected rules the data stream doesn't hold go in `not_in_datastream`, sorted, and aren't loaded. Profile selection is unchanged, so the list shows where the source profile and the built one differ. With `template`, a candidate the data stream lacks is loaded only to check that it uses the template for the product, so the list holds the template's rules alone. For `package_removed` on 26.04 that's 53 of 85 rules, and the call still takes about 1 s.
- A scenario whose `# check =` values match none of the rule's types isn't listed, and the rule's `check_mismatch` counts it. It doesn't count toward `scenario_count`, and its packages don't go in the summary, since Automatus doesn't install them.
- `fix_installs` is `script_installs()` applied to the rule's bash fix text. A rule without a bash fix has an empty list.
- The top level gets `datastream`, with the path relative to the repository and the file's modification time, and `changed_since_build`: the selected rules whose directory has a file outside `tests/` that is newer than the data stream.

**Alternative considered:** keep the rules the data stream lacks, flagged. Automatus never runs their scenarios, so listing their packages as packages CI installs would be wrong.

### 4. Fix installs are per rule

The fix runs for every fail scenario, so `fix_installs` belongs to the rule. A fail scenario whose header doesn't declare a package the fix installs still fails where the package is missing. The result shows both lists, and the reader compares them.

## Risks / Trade-offs

- **The data stream lags the source.** `changed_since_build` only sees changes in the rule's own directory. A template, macro or profile change since the build doesn't show. It compares modification times, so a checkout that rewrites a rule's files lists the rule even when their contents match the build.
- **The bash fix is parsed the same way scripts are**, with the same limits: packages from variables and sourced files aren't found.

## Testing

- Unit tests with a small hand-written data stream: rule IDs, OVAL, SCE and OCIL checks, a bash fix with an `xccdf:sub`, a rule without a fix, and the cache dropping a rewritten file.
- Unit tests for the check match: `any`, `sce` against an OVAL-only rule, and a list of types.
- Integration tests on content master with the hand-written data stream in place of the built one: `not_in_datastream`, a `check_mismatch` count, `fix_installs`, `changed_since_build`, and the error when no data stream is built. These run in CI, which doesn't build data streams.
- A reference test that runs when the content repository has a built data stream. The reader's rule IDs equal what Automatus's `xml_operations.get_all_rules_in_benchmark()` returns, and for a spread of about a dozen rules, plus the first with an SCE check, the first without a bash fix and the first whose fix has an `xccdf:sub`, its check types and bash fix text equal `find_checks_in_rule()` and `find_fix_in_benchmark()`. Each Automatus call parses the whole file, which is why it samples. Mapping SCE to the wrong type makes it fail. CI skips it.
