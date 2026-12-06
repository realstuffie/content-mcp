"""Test scenarios of rules for a product, and the packages they declare and install.

Automatus, in the content tree's tests/ssg_test_suite, loads a rule's scenarios
for a product in six steps. This module repeats them with the ssg functions
Automatus calls:

1. The product's variables, with cmake_build_type set to Debug and
   SSG_TEST_SUITE_ENV set to true. Macros check the second.
2. rule.yml, loaded with ssg.build_yaml.Rule.from_yaml() and normalized for the
   product, which picks overrides such as pkgname@ubuntu2604.
3. The template's scenarios that the rule's tests/test_config.yml allows, minus
   those the rule's tests directory has a file of the same name for, plus the
   rule's own.
4. Each scenario expanded with the rule's ID, title and product. Template
   scenarios also get the template's variables after its template.py.
5. Headers read with ^# <name> = (.*)$. A scenario whose platform header
   doesn't match the product is set aside.
6. The # packages = names installed before any scenario runs, each replaced by
   the product's platform_package_overrides entry when that entry isn't empty.

Scenarios expand in an environment made from the product's variables alone. The
rule's and template's variables are added for each file, so rules share one
environment.
"""

import copy
import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from content_agent.core.discovery.build_artifacts import (
    DatastreamRule,
    find_datastream,
    read_datastream_rules,
)
from content_agent.core.discovery.jinja_expansion import environment_for, expand_file, expand_yaml
from content_agent.core.discovery.rule_paths import product_rule_directories, rule_directories
from content_agent.core.integration import get_content_repository
from content_agent.core.integration.product_variables import load_product_variables
from content_agent.core.integration.ssg_modules import get_ssg_modules
from content_agent.models import (
    DatastreamSource,
    PackageUse,
    RuleScenarioPackages,
    ScenarioError,
    ScenarioPackageInfo,
    ScenarioPackages,
    ScenarioSource,
)

logger = logging.getLogger(__name__)

TESTS_CONFIG_NAME = "test_config.yml"
DEFAULT_PLATFORM = "multi_platform_all"
# A scenario's name has a context before .sh, such as .pass or .fail
_SCENARIO_NAME = re.compile(r".*\.[^.]*\.sh$")

# script_installs(): the package managers it reads, the subcommands that install,
# and the options that take the next word as their value
_PACKAGE_MANAGERS = {"dnf", "dnf5", "yum", "apt-get", "apt", "zypper"}
_INSTALL_SUBCOMMANDS = {"install", "in"}
_OPTIONS_WITH_VALUES = {
    "-o",
    "-c",
    "-t",
    "-r",
    "-x",
    "--setopt",
    "--repo",
    "--enablerepo",
    "--disablerepo",
    "--exclude",
    "--releasever",
    "--installroot",
    "--config",
}
# Where one command ends and the next begins
_COMMAND_SEPARATOR = re.compile(r"\|\||&&|;|\||`|\$\(|[()]|\b(?:then|do|else)\b")
_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def header_values(text: str, name: str) -> list[str] | None:
    """Return the values of a scenario's first `# <name> =` line, or None without one.

    Like Automatus, the values are split on commas and stripped. Empty values are
    dropped.
    """
    found = re.search(rf"^# {re.escape(name)} = (.*)$", text, re.MULTILINE)
    if found is None:
        return None
    return [value.strip() for value in found.group(1).split(",") if value.strip()]


def map_packages(packages: list[str], overrides: dict[str, Any] | None) -> list[str]:
    """Return the packages Automatus installs for header names on a product."""
    mapped: list[str] = []
    for package in packages:
        replacement = (overrides or {}).get(package)
        name = str(replacement) if replacement else package
        if name not in mapped:
            mapped.append(name)
    return mapped


def script_installs(text: str) -> list[str]:
    """Return the packages that install commands in an expanded script name.

    Reads dnf, yum, apt-get, apt and zypper commands whose subcommand is install
    (or zypper's in). Options and their values, module and group installs, and
    arguments with `=`, `$` or `/` are skipped, as are comments. Packages named
    by variables, installed by sourced files or by other tools aren't found.
    """
    found: list[str] = []
    for line in text.replace("\\\n", " ").splitlines():
        if line.lstrip().startswith("#"):
            continue
        for command in _COMMAND_SEPARATOR.split(line):
            for package in _command_installs(command.split()):
                if package not in found:
                    found.append(package)
    return found


def _command_installs(words: list[str]) -> list[str]:
    # Leading variable assignments, as in DEBIAN_FRONTEND=noninteractive apt-get
    while words and _ASSIGNMENT.match(words[0]):
        words = words[1:]
    if not words or words[0].rsplit("/", 1)[-1] not in _PACKAGE_MANAGERS:
        return []

    subcommand_seen = False
    packages: list[str] = []
    skip_next = False
    for word in words[1:]:
        if word.startswith("#") or "<" in word or ">" in word:
            break
        if skip_next:
            skip_next = False
            continue
        if word.startswith("-"):
            skip_next = word in _OPTIONS_WITH_VALUES
            continue
        if not subcommand_seen:
            if word not in _INSTALL_SUBCOMMANDS:
                # Another subcommand, or a module or group install
                return []
            subcommand_seen = True
            continue
        name = word.strip("\"'")
        if name and not any(character in name for character in "=$/"):
            packages.append(name)
    return packages


def check_matches(scenario_checks: list[str], rule_checks: frozenset[str]) -> bool:
    """Return whether Automatus runs a scenario with these `# check =` values for a rule.

    A scenario runs when its values include `any` or one of the rule's check types.
    """
    return "any" in scenario_checks or any(check in rule_checks for check in scenario_checks)


def _changed_since(rule_dir: Path, built: float) -> bool:
    """Return whether a file in the rule's directory, outside tests/, is newer than `built`."""
    for path in rule_dir.rglob("*"):
        if path.relative_to(rule_dir).parts[0] == "tests" or not path.is_file():
            continue
        if path.stat().st_mtime > built:
            return True
    return False


class ScenarioDiscovery:
    """Load rules' test scenarios for a product the way Automatus does."""

    def __init__(self) -> None:
        self.content_repo = get_content_repository()

    def get_scenario_packages(
        self,
        product: str,
        rule_ids: list[str] | None = None,
        profile_id: str | None = None,
        template: str | None = None,
        include_all: bool = False,
        datastream: bool = False,
    ) -> ScenarioPackages:
        """Return the packages the selected rules' scenarios declare and install.

        With `datastream`, rules come from the product's built data stream as well:
        rules it doesn't hold aren't loaded, scenarios whose `# check =` the rule's
        checks don't match are left out, and each rule lists what its bash fix
        installs.

        Raises:
            ValueError: Without exactly one of rule_ids, profile_id or template, for
                an unknown product, profile or template, or for a data stream that
                isn't built
        """
        if sum(selector is not None for selector in (rule_ids, profile_id, template)) != 1:
            raise ValueError("Give exactly one of rule_ids, profile_id or template")

        variables = self._test_variables(product)
        rule_dirs = self._rule_dirs(product)
        selected, unknown, selection = self._select(
            product, rule_dirs, rule_ids, profile_id, template
        )
        result = ScenarioPackages(product=product, selection=selection, unknown_rules=unknown)

        datastream_rules: dict[str, DatastreamRule] | None = None
        built = 0.0
        if datastream:
            path = find_datastream(self.content_repo.path, product)
            if path is None:
                raise ValueError(
                    f"No data stream built for {product}: build/ssg-{product}-ds.xml not found"
                )
            datastream_rules = read_datastream_rules(path)
            built = path.stat().st_mtime
            repo = self.content_repo.path
            built_utc = datetime.fromtimestamp(built, tz=UTC)
            # astimezone() with no zone converts to the zone the server detects
            # (TZ, or the system's), with the offset in force at that time
            built_local = built_utc.astimezone()
            result.datastream = DatastreamSource(
                path=str(path.relative_to(repo) if path.is_relative_to(repo) else path),
                built=built_utc,
                built_local=built_local,
                timezone=built_local.tzname() or "",
            )

        for rule_id in sorted(selected):
            rule_dir = rule_dirs[rule_id]
            if datastream_rules is not None and rule_id not in datastream_rules:
                if (
                    template is None
                    or self._rule_template(rule_dir, product, variables, result.errors) == template
                ):
                    result.not_in_datastream.append(rule_id)
                continue
            rule_result = self._rule_scenarios(
                rule_id,
                rule_dir,
                product,
                variables,
                include_all,
                result.errors,
                datastream_rules.get(rule_id) if datastream_rules is not None else None,
            )
            # A rule can pick its template with Jinja2, so a template selects the
            # rules that use it for this product
            if template is not None and rule_result.template != template:
                continue
            if datastream_rules is not None and _changed_since(rule_dir, built):
                result.changed_since_build.append(rule_id)
            shown = rule_result.scenarios or rule_result.fix_installs or rule_result.check_mismatch
            if include_all or shown:
                result.rules.append(rule_result)
            else:
                result.rules_without_packages += 1
        result.packages = _package_uses(result.rules)
        return result

    def _rule_template(
        self,
        rule_dir: Path,
        product: str,
        variables: dict[str, Any],
        errors: list[ScenarioError],
    ) -> Any:
        """Return the name of the template a rule uses for the product, or None.

        A rule that fails to load goes in `errors`, as in _rule_scenarios().
        """
        try:
            rule = self._load_rule(rule_dir / "rule.yml", product, variables)
        except Exception as e:
            errors.append(ScenarioError(rule_id=rule_dir.name, message=str(e)))
            return None
        return rule.template.get("name") if rule.template else None

    def _test_variables(self, product: str) -> dict[str, Any]:
        """Return the variables Automatus expands a product's scenarios with."""
        repo = self.content_repo.path
        if not (repo / "products" / product / "product.yml").is_file():
            raise ValueError(f"Product not found: {product}")
        variables = load_product_variables(get_ssg_modules().products, repo, product)
        if variables is None:
            raise ValueError(f"Could not load product: {product}")
        variables.update(cmake_build_type="Debug", SSG_TEST_SUITE_ENV=True)
        return variables

    def _rule_dirs(self, product: str) -> dict[str, Path]:
        """Map the ID of each rule the product's directories hold to its directory.

        A product that names no rule directory, as in minimal test repositories,
        gets every directory the build reads rules from, as rule_directories()
        finds them. One whose directories are all missing has no rules.
        """
        repo = self.content_repo.path
        directories = product_rule_directories(repo, product)
        if directories is None:
            directories = rule_directories(repo)
        rule_dirs: dict[str, Path] = {}
        for directory in directories:
            for rule_yml in sorted(directory.rglob("rule.yml")):
                rule_dirs.setdefault(rule_yml.parent.name, rule_yml.parent)
        return rule_dirs

    def _select(
        self,
        product: str,
        rule_dirs: dict[str, Path],
        rule_ids: list[str] | None,
        profile_id: str | None,
        template: str | None,
    ) -> tuple[set[str], list[str], str]:
        """Return the selected rule IDs, requested IDs with no rule, and a description."""
        if rule_ids is not None:
            wanted = set(rule_ids)
            selection = f"{len(wanted)} rule ID{'' if len(wanted) == 1 else 's'}"
        elif profile_id is not None:
            from content_agent.core.discovery.rules import RuleDiscovery

            in_profile = RuleDiscovery().rules_in_profile(product, profile_id)
            if in_profile is None:
                raise ValueError(f"Profile not found: {profile_id} in {product}")
            wanted = in_profile
            selection = f"profile {profile_id}"
        else:
            assert template is not None
            if not (self.content_repo.path / "shared" / "templates" / template).is_dir():
                raise ValueError(f"Template not found: {template}")
            # Rules that name the template in any branch; get_scenario_packages()
            # keeps those that use it for the product
            named = re.compile(rf"^\s*name:\s*['\"]?{re.escape(template)}['\"]?\s*$", re.M)
            wanted = {
                rule_id
                for rule_id, rule_dir in rule_dirs.items()
                if named.search((rule_dir / "rule.yml").read_text(errors="replace"))
            }
            selection = f"template {template}"
        unknown = sorted(rule_id for rule_id in wanted if rule_id not in rule_dirs)
        return wanted - set(unknown), unknown, selection

    def _rule_scenarios(
        self,
        rule_id: str,
        rule_dir: Path,
        product: str,
        variables: dict[str, Any],
        include_all: bool,
        errors: list[ScenarioError],
        datastream_rule: DatastreamRule | None = None,
    ) -> RuleScenarioPackages:
        get_ssg_modules()
        import ssg.jinja
        import ssg.utils

        info = RuleScenarioPackages(rule_id=rule_id)
        if datastream_rule is not None:
            info.fix_installs = script_installs(datastream_rule.bash_fix or "")
        try:
            rule = self._load_rule(rule_dir / "rule.yml", product, variables)
            info.template = rule.template.get("name") if rule.template else None
            rule_variables = {"rule_id": rule.id_, "rule_title": rule.title, "products": {product}}
            entries = self._scenario_files(rule, rule_dir / "tests", variables)
            template_variables = (
                self._template_variables(rule, rule_id)
                if any(source is ScenarioSource.TEMPLATE for _, source, _ in entries)
                else {}
            )
        except Exception as e:
            errors.append(ScenarioError(rule_id=rule_id, message=str(e)))
            return info

        overrides = variables.get("platform_package_overrides")
        # Scenarios with the same source and package lists, by those lists
        groups: dict[tuple[Any, ...], list[str]] = {}
        for name, source, path in entries:
            file_variables = {**variables, **rule_variables}
            if source is ScenarioSource.TEMPLATE:
                file_variables = ssg.utils.merge_dicts(file_variables, template_variables)
            try:
                text = expand_file(ssg.jinja, path, variables, file_variables)
            except Exception as e:
                errors.append(ScenarioError(rule_id=rule_id, scenario=name, message=str(e)))
                continue

            # Automatus checks the check type before the platform
            checks = header_values(text, "check") or ["any"]
            if datastream_rule is not None and not check_matches(checks, datastream_rule.checks):
                info.check_mismatch += 1
                continue
            platform = ",".join(header_values(text, "platform") or [DEFAULT_PLATFORM])
            if not ssg.utils.is_applicable_for_product(platform, product):
                info.not_applicable += 1
                continue
            info.scenario_count += 1

            packages = header_values(text, "packages") or []
            installs = map_packages(packages, overrides)
            in_script = script_installs(text)
            if not include_all and not packages and not in_script:
                continue
            declared = set(packages) | set(installs)
            undeclared = [package for package in in_script if package not in declared]
            key = (source, tuple(packages), tuple(installs), tuple(in_script), tuple(undeclared))
            groups.setdefault(key, []).append(name)

        info.scenarios = sorted(
            (
                ScenarioPackageInfo(
                    names=sorted(names),
                    source=source,
                    packages=list(packages),
                    installs=list(installs),
                    script_installs=list(in_script),
                    undeclared=list(undeclared),
                )
                for (source, packages, installs, in_script, undeclared), names in groups.items()
            ),
            key=lambda group: group.names[0],
        )
        return info

    def _load_rule(self, rule_yml: Path, product: str, variables: dict[str, Any]) -> Any:
        """Load a rule for a product as Automatus does, with the scenarios' variables."""
        modules = get_ssg_modules()
        import ssg.jinja

        with environment_for(ssg.jinja, variables) as expanded:
            rule = modules.build_yaml.Rule.from_yaml(str(rule_yml), expanded)
        rule.normalize(product)
        return rule

    def _scenario_files(
        self, rule: Any, tests_dir: Path, variables: dict[str, Any]
    ) -> list[tuple[str, ScenarioSource, Path]]:
        """Return the rule's scenario files: (name, source, path), sorted by name.

        Like Automatus, template files are keyed by their path in the template's
        tests directory and the rule's own files by name. A template file is
        dropped when the rule has a file at that path, and then every file is
        keyed by name, template files first, so a rule's file replaces a
        template file of the same name in any subdirectory. Of two template
        files with the same name, the later in path order is kept.
        """
        own = {}
        if tests_dir.is_dir():
            own = {
                path.name: path
                for path in tests_dir.iterdir()
                if path.is_file() and not path.name.endswith(".swp")
            }
        by_name: dict[str, tuple[ScenarioSource, Path]] = {}
        if rule.template and rule.template.get("vars"):
            for relative, path in self._template_files(rule, tests_dir, variables).items():
                if relative not in own:
                    by_name[path.name] = (ScenarioSource.TEMPLATE, path)
        for name, path in own.items():
            by_name[name] = (ScenarioSource.RULE, path)
        return [
            (name, source, path)
            for name, (source, path) in sorted(by_name.items())
            if _SCENARIO_NAME.match(name)
        ]

    def _template_files(
        self, rule: Any, tests_dir: Path, variables: dict[str, Any]
    ) -> dict[str, Path]:
        """Return the template's test files the rule's test_config.yml allows."""
        get_ssg_modules()
        import ssg.utils

        base = self.content_repo.path / "shared" / "templates" / rule.template["name"] / "tests"
        if not base.is_dir():
            return {}
        files = {
            str(path.relative_to(base)): path
            for path in sorted(base.rglob("*"))
            if path.is_file() and not path.name.endswith(".swp")
        }
        config: dict[str, Any] = {}
        config_path = tests_dir / TESTS_CONFIG_NAME
        if config_path.is_file():
            config = expand_yaml(get_ssg_modules().yaml, config_path, variables) or {}
        allowed = ssg.utils.select_templated_tests(config, files.keys())
        return {relative: files[relative] for relative in sorted(allowed)}

    def _template_variables(self, rule: Any, rule_id: str) -> dict[str, Any]:
        """Return the template's variables for the rule after its template.py."""
        modules = get_ssg_modules()
        name = rule.template["name"]
        template = modules.templates.Template.load_template(
            str(self.content_repo.path / "shared" / "templates"), name
        )
        if template is None:
            raise ValueError(f"Rule uses template '{name}', which doesn't exist")
        parameters = copy.deepcopy(rule.template["vars"])
        parameters["_rule_id"] = rule_id
        return dict(template.preprocess(parameters, "tests"))


def _package_uses(rules: list[RuleScenarioPackages]) -> list[PackageUse]:
    uses: dict[str, set[str]] = {}
    for rule in rules:
        for scenario in rule.scenarios:
            for package in scenario.installs:
                uses.setdefault(package, set()).add(rule.rule_id)
    return [PackageUse(package=package, rules=sorted(ids)) for package, ids in sorted(uses.items())]


def get_scenario_packages(
    product: str,
    rule_ids: list[str] | None = None,
    profile_id: str | None = None,
    template: str | None = None,
    include_all: bool = False,
    datastream: bool = False,
) -> ScenarioPackages:
    """Return the packages the selected rules' test scenarios declare and install.

    Args:
        product: Product the scenarios are expanded for
        rule_ids: Rules to read
        profile_id: Read the rules this profile selects for the product
        template: Read every rule that uses this template
        include_all: List every scenario that applies, not only those with packages
        datastream: Also read the product's built data stream

    Exactly one of rule_ids, profile_id and template must be given.
    """
    return ScenarioDiscovery().get_scenario_packages(
        product,
        rule_ids=rule_ids,
        profile_id=profile_id,
        template=template,
        include_all=include_all,
        datastream=datastream,
    )
