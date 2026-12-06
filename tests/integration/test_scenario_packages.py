"""Integration tests for the packages test scenarios declare and install."""

import json
import os
import types
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from tests.conftest import requires_content_repo


def _packages(product, **selectors):
    from content_agent.core.discovery.scenarios import get_scenario_packages

    return get_scenario_packages(product, **selectors)


def _rule(result, rule_id):
    return next(rule for rule in result.rules if rule.rule_id == rule_id)


def _scenario(rule, name):
    """Return the entry that lists the scenario `name`."""
    return next(scenario for scenario in rule.scenarios if name in scenario.names)


def _names(rule):
    """Return the names of every scenario a rule lists, from all its entries."""
    return [name for scenario in rule.scenarios for name in scenario.names]


@requires_content_repo
class TestScenarioLoading:
    def test_template_scenario_header(self, real_content_repo):
        result = _packages("rhel9", rule_ids=["service_avahi-daemon_disabled"])

        scenario = _scenario(
            _rule(result, "service_avahi-daemon_disabled"), "service_disabled.pass.sh"
        )
        assert scenario.source == "template"
        assert scenario.packages == ["avahi"]
        assert scenario.installs == ["avahi"]

    def test_name_the_product_maps(self, real_content_repo):
        result = _packages("ubuntu2604", rule_ids=["file_cron_deny_not_exist"])

        rule = _rule(result, "file_cron_deny_not_exist")
        assert rule.scenarios
        for scenario in rule.scenarios:
            assert scenario.packages == ["crontabs"]
            assert scenario.installs == ["cron"]

    def test_template_scenarios_a_rule_denies(self, real_content_repo):
        result = _packages(
            "ubuntu2604", rule_ids=["package_openssh-server_installed"], include_all=True
        )

        rule = _rule(result, "package_openssh-server_installed")
        assert [(s.names, s.source) for s in rule.scenarios] == [
            (["package-installed.pass.sh"], "template")
        ]

    def test_rules_own_file_replaces_the_templates(self, real_content_repo):
        result = _packages("ubuntu2604", rule_ids=["package_bind_removed"], include_all=True)

        rule = _rule(result, "package_bind_removed")
        installed = [s for s in rule.scenarios if "package-installed.fail.sh" in s.names]
        assert [s.source for s in installed] == ["rule"]

    def test_script_installs_without_a_header(self, real_content_repo):
        result = _packages("ubuntu2604", rule_ids=["firewall_single_service_active"])

        rule = _rule(result, "firewall_single_service_active")
        assert rule.scenarios
        for scenario in rule.scenarios:
            assert scenario.packages == []
            assert set(scenario.script_installs) == {"iptables", "nftables", "ufw"}
            assert scenario.undeclared == scenario.script_installs

    def test_scenarios_for_another_platform_are_counted(self, real_content_repo):
        rhel = _rule(
            _packages("rhel9", rule_ids=["chronyd_run_as_chrony_user"], include_all=True),
            "chronyd_run_as_chrony_user",
        )
        ubuntu = _rule(
            _packages("ubuntu2604", rule_ids=["chronyd_run_as_chrony_user"], include_all=True),
            "chronyd_run_as_chrony_user",
        )

        assert not any(name.startswith("ubuntu_") for name in _names(rhel))
        assert any(name.startswith("ubuntu_") for name in _names(ubuntu))
        assert rhel.not_applicable > 0
        assert rhel.scenario_count == len(_names(rhel))


@requires_content_repo
class TestOutputSize:
    def test_scenarios_with_the_same_package_lists_share_an_entry(self, real_content_repo):
        result = _packages("ubuntu2604", rule_ids=["file_cron_deny_not_exist"])

        rule = _rule(result, "file_cron_deny_not_exist")
        assert [(s.names, s.packages, s.installs) for s in rule.scenarios] == [
            (["dne.pass.sh", "exists.fail.sh"], ["crontabs"], ["cron"])
        ]

    def test_entries_differ_and_cover_every_scenario(self, real_content_repo):
        result = _packages("ubuntu2604", template="package_removed", include_all=True)

        for rule in result.rules:
            keys = [
                (s.source, s.packages, s.installs, s.script_installs, s.undeclared)
                for s in rule.scenarios
            ]
            assert len(keys) == len({repr(key) for key in keys}), rule.rule_id
            assert all(s.names == sorted(s.names) for s in rule.scenarios), rule.rule_id
            firsts = [s.names[0] for s in rule.scenarios]
            assert firsts == sorted(firsts), rule.rule_id
            assert len(_names(rule)) == rule.scenario_count, rule.rule_id

    def test_rules_with_nothing_to_show_are_counted(self, real_content_repo):
        rule_ids = ["account_unique_name", "file_cron_deny_not_exist"]

        trimmed = _packages("ubuntu2604", rule_ids=rule_ids)
        everything = _packages("ubuntu2604", rule_ids=rule_ids, include_all=True)

        assert _rule(everything, "account_unique_name").scenarios
        assert not any(_rule(everything, "account_unique_name").scenarios[0].packages)
        assert [rule.rule_id for rule in trimmed.rules] == ["file_cron_deny_not_exist"]
        assert trimmed.rules_without_packages == 1
        assert [rule.rule_id for rule in everything.rules] == sorted(rule_ids)
        assert everything.rules_without_packages == 0


@requires_content_repo
class TestRuleSelection:
    def test_unknown_rule(self, real_content_repo):
        result = _packages("ubuntu2604", rule_ids=["package_aide_installed", "no_such_rule"])

        assert [rule.rule_id for rule in result.rules] == ["package_aide_installed"]
        assert result.unknown_rules == ["no_such_rule"]

    def test_package_two_rules_need(self, real_content_repo):
        result = _packages(
            "ubuntu2604", rule_ids=["file_cron_deny_not_exist", "file_permissions_cron_allow"]
        )

        cron = [use for use in result.packages if use.package == "cron"]
        assert len(cron) == 1
        assert cron[0].rules == ["file_cron_deny_not_exist", "file_permissions_cron_allow"]

    @pytest.mark.parametrize(
        ("product", "used", "unused"),
        [
            ("sle15", "package_removed_guard_var", "package_removed"),
            ("ubuntu2604", "package_removed", "package_removed_guard_var"),
        ],
    )
    def test_template_a_rule_picks_for_the_product(self, real_content_repo, product, used, unused):
        # package_nftables_removed picks its template with Jinja2:
        # package_removed_guard_var on sle12 and sle15, package_removed elsewhere
        selected = _packages(product, template=used)
        other = _packages(product, template=unused)

        assert "package_nftables_removed" in {rule.rule_id for rule in selected.rules}
        assert "package_nftables_removed" not in {rule.rule_id for rule in other.rules}
        assert {rule.template for rule in selected.rules} == {used}

    def test_profile_selects_its_rules(self, real_content_repo):
        from content_agent.core.discovery.rules import RuleDiscovery

        result = _packages("ubuntu2604", profile_id="cis_level1_server", include_all=True)

        expected = RuleDiscovery().rules_in_profile("ubuntu2604", "cis_level1_server")
        assert expected
        assert {rule.rule_id for rule in result.rules} | set(result.unknown_rules) == expected

    @pytest.mark.parametrize(
        ("selectors", "message"),
        [
            ({"product": "no_such_product", "template": "package_removed"}, "Product not found"),
            ({"product": "rhel9", "profile_id": "no_such_profile"}, "Profile not found"),
            ({"product": "rhel9", "template": "no_such_template"}, "Template not found"),
        ],
    )
    def test_unknown_names(self, real_content_repo, selectors, message):
        with pytest.raises(ValueError, match=message):
            _packages(**selectors)


@requires_content_repo
class TestTool:
    @pytest.mark.asyncio
    async def test_tool_returns_a_summary_and_the_result(self, real_content_repo):
        from content_agent.server.handlers.tools import handle_tool_call

        result = await handle_tool_call(
            "get_scenario_packages",
            {"product": "ubuntu2604", "rule_ids": ["file_cron_deny_not_exist"]},
        )

        summary, _, body = result[0]["text"].partition("\n\n")
        assert summary == (
            "Scenario packages for ubuntu2604 (1 rule ID): rules 1, without packages 0, "
            "scenarios that declare packages 2, that install packages they don't declare 0, "
            "packages to install 1"
        )
        assert json.loads(body)["packages"] == [
            {"package": "cron", "rules": ["file_cron_deny_not_exist"]}
        ]

    @pytest.mark.asyncio
    async def test_two_selectors_are_an_error(self, real_content_repo):
        from content_agent.server.handlers.tools import handle_tool_call

        with pytest.raises(ValueError, match="rule_ids, profile_id or template"):
            await handle_tool_call(
                "get_scenario_packages",
                {"product": "rhel9", "rule_ids": ["a"], "template": "package_removed"},
            )


def _automatus_common(repo_path: Path):
    """Import Automatus's loader from the content tree.

    Skips only when the tree has no tests/ssg_test_suite. Any error importing
    it fails the test, so a change that breaks the import shows in CI instead
    of turning these comparisons into skips.

    Its modules import each other as tests.ssg_test_suite, and this project's
    tests package has that name, so the content tree's tests directory is added
    to the package's path.
    """
    if not (repo_path / "tests" / "ssg_test_suite").is_dir():
        pytest.skip("The content tree has no tests/ssg_test_suite")

    import tests

    content_tests = str(repo_path / "tests")
    if content_tests not in tests.__path__:
        tests.__path__.append(content_tests)
    from tests.ssg_test_suite import common
    from tests.ssg_test_suite.rule import Scenario

    return common, Scenario


def _automatus_scenarios(
    common, scenario_class, rule_dir: Path, product: str, product_yaml: dict
) -> dict:
    """Load a rule's scenarios with Automatus's own functions.

    Returns {name: (packages after overrides, applies)}.
    """
    import ssg.jinja

    overrides = product_yaml.get("platform_package_overrides") or {}
    rule, local_env = common.load_rule_and_env(str(rule_dir), product_yaml, product)
    tests_dir = str(rule_dir / "tests")
    templated = common.fetch_templated_tests_paths(
        types.SimpleNamespace(rule=rule, directory=tests_dir), product_yaml
    )
    local = common.fetch_local_tests_paths(tests_dir)
    for name in local:
        templated.pop(name, None)
    contents = common.load_templated_tests(templated.values(), rule.template, local_env)
    contents.update(
        (Path(path).name, ssg.jinja.process_file(path, local_env)) for path in local.values()
    )
    loaded = {}
    for name, text in contents.items():
        if not name.endswith(".sh") or name.count(".") < 2:
            continue
        scenario = scenario_class(name, text)
        packages = [overrides.get(p) or p for p in scenario.script_params["packages"]]
        loaded[name] = (sorted(set(packages)), scenario.matches_platform(product))
    return loaded


@requires_content_repo
@pytest.mark.parametrize("product", ["ubuntu2604", "rhel9"])
@pytest.mark.parametrize("template", ["package_installed", "package_removed", "service_disabled"])
def test_scenarios_match_automatus(real_content_repo, product, template):
    common, scenario_class = _automatus_common(real_content_repo.path)
    from content_agent.core.discovery.scenarios import ScenarioDiscovery

    discovery = ScenarioDiscovery()
    rule_dirs = discovery._rule_dirs(product)
    result = discovery.get_scenario_packages(product, template=template, include_all=True)
    assert result.rules
    assert not result.errors

    # Automatus expands with ssg.jinja's single environment, made by its first
    # expansion. Start it fresh, so it isn't one the server made for its own use.
    import ssg.jinja

    from content_agent.core.discovery import jinja_expansion

    jinja_expansion._set_environment(ssg.jinja, None)
    product_yaml = common.get_product_context(product)
    try:
        for rule in result.rules:
            expected = _automatus_scenarios(
                common, scenario_class, rule_dirs[rule.rule_id], product, product_yaml
            )
            applies = {name: packages for name, (packages, ok) in expected.items() if ok}
            got = {name: sorted(set(s.installs)) for s in rule.scenarios for name in s.names}
            assert got == applies, rule.rule_id
            assert rule.not_applicable == len(expected) - len(applies), rule.rule_id
    finally:
        jinja_expansion._set_environment(ssg.jinja, None)


_RULE_PREFIX = "xccdf_org.ssgproject.content_rule_"
_OVAL = "http://oval.mitre.org/XMLSchema/oval-definitions-5"


def _write_datastream(path: Path, rules: dict) -> Path:
    """Write a minimal data stream: {rule_id: (check systems, bash fix or None)}."""
    body = []
    for rule_id, (systems, fix) in rules.items():
        body.append(f'<xccdf-1.2:Rule id="{_RULE_PREFIX}{rule_id}">')
        if fix is not None:
            body.append(f'<xccdf-1.2:fix system="urn:xccdf:fix:script:sh">{fix}</xccdf-1.2:fix>')
        body += [f'<xccdf-1.2:check system="{system}"/>' for system in systems]
        body.append("</xccdf-1.2:Rule>")
    path.write_text(
        '<ds:data-stream-collection xmlns:ds="http://scap.nist.gov/schema/scap/source/1.2" '
        'xmlns:xccdf-1.2="http://checklists.nist.gov/xccdf/1.2"><ds:component id="c">'
        '<xccdf-1.2:Benchmark id="xccdf_org.ssgproject.content_benchmark_TEST">'
        + "".join(body)
        + "</xccdf-1.2:Benchmark></ds:component></ds:data-stream-collection>"
    )
    return path


@pytest.fixture
def built(tmp_path, monkeypatch):
    """A hand-written data stream in place of the product's built one."""
    from content_agent.core.discovery import build_artifacts, scenarios

    path = _write_datastream(
        tmp_path / "ssg-ubuntu2604-ds.xml",
        {
            "package_aide_installed": ([_OVAL], 'apt-get install -y "aide"'),
            "set_nftables_table": ([_OVAL], None),
            "file_cron_deny_not_exist": ([_OVAL], None),
        },
    )
    monkeypatch.setattr(scenarios, "find_datastream", lambda repo, product: path)
    build_artifacts._datastream_cache.clear()
    yield path
    build_artifacts._datastream_cache.clear()


_SELECTED = [
    "package_aide_installed",
    "set_nftables_table",
    "file_cron_deny_not_exist",
    "package_rsh-server_removed",
]


@requires_content_repo
class TestDatastream:
    def test_rule_the_data_stream_lacks(self, real_content_repo, built):
        result = _packages("ubuntu2604", rule_ids=_SELECTED, datastream=True)

        assert result.not_in_datastream == ["package_rsh-server_removed"]
        assert "package_rsh-server_removed" not in {rule.rule_id for rule in result.rules}
        assert result.datastream is not None
        assert result.datastream.path == str(built)

    def test_build_time_in_utc_and_the_detected_zone(self, real_content_repo, built):
        from datetime import datetime, timedelta

        os.utime(built, (1764000000, 1764000000))  # 2025-11-24 16:00 UTC
        result = _packages("ubuntu2604", rule_ids=_SELECTED, datastream=True)

        source = result.datastream
        assert source is not None
        local = datetime.fromtimestamp(1764000000).astimezone()
        assert source.built.timestamp() == source.built_local.timestamp() == 1764000000
        assert source.built.utcoffset() == timedelta(0)
        assert source.built_local.utcoffset() == local.utcoffset()
        assert source.timezone == local.tzname()

    def test_fix_installs(self, real_content_repo, built):
        result = _packages("ubuntu2604", rule_ids=_SELECTED, datastream=True)

        assert _rule(result, "package_aide_installed").fix_installs == ["aide"]
        assert _rule(result, "file_cron_deny_not_exist").fix_installs == []

    def test_scenarios_for_a_check_the_rule_lacks(self, real_content_repo, built):
        tests_dir = real_content_repo.path / "linux_os"
        sce = [
            path
            for path in next(tests_dir.rglob("set_nftables_table")).glob("tests/*.sh")
            if "# check = sce" in path.read_text()
        ]
        result = _packages("ubuntu2604", rule_ids=_SELECTED, datastream=True, include_all=True)

        rule = _rule(result, "set_nftables_table")
        assert sce
        assert rule.check_mismatch == len(sce)
        assert not {path.name for path in sce} & set(_names(rule))

    def test_rules_changed_after_the_build(self, real_content_repo, built):
        os.utime(built, (1, 1))
        old = _packages("ubuntu2604", rule_ids=_SELECTED, datastream=True)
        os.utime(built, (4102444800, 4102444800))  # 2100
        new = _packages("ubuntu2604", rule_ids=_SELECTED, datastream=True)

        assert old.changed_since_build == sorted(set(_SELECTED) - set(old.not_in_datastream))
        assert new.changed_since_build == []

    def test_template_lists_only_its_rules_the_data_stream_lacks(self, real_content_repo, built):
        without = _packages("ubuntu2604", template="package_installed", include_all=True)
        with_datastream = _packages(
            "ubuntu2604", template="package_installed", datastream=True, include_all=True
        )

        assert [rule.rule_id for rule in with_datastream.rules] == ["package_aide_installed"]
        assert {rule.rule_id for rule in without.rules} == {
            "package_aide_installed",
            *with_datastream.not_in_datastream,
        }

    def test_without_the_option_nothing_is_read(self, real_content_repo, built):
        result = _packages("ubuntu2604", rule_ids=_SELECTED)

        assert result.datastream is None
        assert result.not_in_datastream == []
        assert _rule(result, "package_aide_installed").fix_installs == []

    def test_no_data_stream_built(self, real_content_repo, monkeypatch):
        from content_agent.core.discovery import scenarios

        monkeypatch.setattr(scenarios, "find_datastream", lambda repo, product: None)

        with pytest.raises(ValueError, match="build/ssg-ubuntu2604-ds.xml"):
            _packages("ubuntu2604", rule_ids=_SELECTED, datastream=True)

    @pytest.mark.asyncio
    async def test_tool_summary_names_the_data_stream(self, real_content_repo, built):
        from content_agent.server.handlers.tools import handle_tool_call

        result = await handle_tool_call(
            "get_scenario_packages",
            {"product": "ubuntu2604", "rule_ids": _SELECTED, "datastream": True},
        )

        summary = result[0]["text"].partition("\n\n")[0]
        assert f"data stream {built}" in summary
        assert "rules not in it 1" in summary
        assert " UTC (" in summary


def _fail_to_load(monkeypatch, rule_id: str) -> None:
    """Make loading one rule raise, as a broken rule.yml would."""
    from content_agent.core.discovery.scenarios import ScenarioDiscovery

    load = ScenarioDiscovery._load_rule

    def failing(self, rule_yml, product, variables):
        if rule_yml.parent.name == rule_id:
            raise ValueError(f"cannot load {rule_id}")
        return load(self, rule_yml, product, variables)

    monkeypatch.setattr(ScenarioDiscovery, "_load_rule", failing)


@requires_content_repo
class TestErrors:
    def test_rule_that_fails_to_load(self, real_content_repo, monkeypatch):
        _fail_to_load(monkeypatch, "package_sudo_installed")

        result = _packages(
            "ubuntu2604", rule_ids=["package_sudo_installed", "package_aide_installed"]
        )

        assert [rule.rule_id for rule in result.rules if rule.scenarios] == [
            "package_aide_installed"
        ]
        assert [(e.rule_id, e.scenario, e.message) for e in result.errors] == [
            ("package_sudo_installed", None, "cannot load package_sudo_installed")
        ]

    @pytest.mark.parametrize("datastream", [False, True])
    def test_template_candidate_that_fails_to_load(
        self, real_content_repo, monkeypatch, built, datastream
    ):
        # With the hand-written data stream, package_sudo_installed is a candidate
        # the data stream lacks, so with datastream it's only loaded to check its
        # template
        _fail_to_load(monkeypatch, "package_sudo_installed")

        result = _packages("ubuntu2604", template="package_installed", datastream=datastream)

        assert "package_sudo_installed" in {e.rule_id for e in result.errors}
        assert "package_sudo_installed" not in {rule.rule_id for rule in result.rules}
        assert "package_sudo_installed" not in result.not_in_datastream

    def test_scenario_that_fails_to_expand(self, real_content_repo, monkeypatch):
        from content_agent.core.discovery import scenarios

        expand = scenarios.expand_file

        def failing(jinja, path, substitutions, file_variables=None):
            if Path(path).name == "package-installed.pass.sh":
                raise ValueError("cannot expand")
            return expand(jinja, path, substitutions, file_variables)

        monkeypatch.setattr(scenarios, "expand_file", failing)

        result = _packages("ubuntu2604", rule_ids=["package_aide_installed"])

        assert [(e.rule_id, e.scenario) for e in result.errors] == [
            ("package_aide_installed", "package-installed.pass.sh")
        ]
        rule = _rule(result, "package_aide_installed")
        assert "package-installed.pass.sh" not in _names(rule)
        assert rule.scenarios


@requires_content_repo
def test_datastream_reader_matches_automatus(real_content_repo):
    from content_agent.core.discovery.build_artifacts import read_datastream_rules

    paths = sorted((real_content_repo.path / "build").glob("ssg-*-ds.xml"))
    if not paths:
        pytest.skip("No data stream is built in the content repository")
    _automatus_common(real_content_repo.path)
    from tests.ssg_test_suite import xml_operations

    xccdf = "{http://checklists.nist.gov/xccdf/1.2}"
    for path in paths:
        rules = read_datastream_rules(path)
        benchmark = next(
            element.get("id")
            for _, element in ET.iterparse(path)
            if element.tag == f"{xccdf}Benchmark"
        )
        automatus_ids = xml_operations.get_all_rules_in_benchmark(str(path), benchmark)
        assert set(rules) == {rule_id.removeprefix(_RULE_PREFIX) for rule_id in automatus_ids}

        # Each Automatus call parses the whole file, so check a spread of rules, plus
        # the first with an SCE check, without a bash fix, and with an xccdf:sub in it
        sample = set(sorted(rules)[:: max(1, len(rules) // 12)])
        with_sce = [rule_id for rule_id, rule in sorted(rules.items()) if "sce" in rule.checks]
        no_fix = [rule_id for rule_id, rule in sorted(rules.items()) if rule.bash_fix is None]
        sample.update(with_sce[:1] + no_fix[:1])
        for _, element in ET.iterparse(path):
            if element.tag == f"{xccdf}Rule" and any(
                fix.get("system") == "urn:xccdf:fix:script:sh" and len(fix)
                for fix in element.findall(f"{xccdf}fix")
            ):
                sample.add(element.get("id", "").removeprefix(_RULE_PREFIX))
                break
        for rule_id in sorted(sample):
            checks = xml_operations.find_checks_in_rule(
                str(path), benchmark, _RULE_PREFIX + rule_id
            )
            fix = xml_operations.find_fix_in_benchmark(
                str(path), benchmark, _RULE_PREFIX + rule_id, "bash"
            )
            assert rules[rule_id].checks == checks, rule_id
            assert rules[rule_id].bash_fix == (
                "".join(fix.itertext()) if fix is not None else None
            ), rule_id
