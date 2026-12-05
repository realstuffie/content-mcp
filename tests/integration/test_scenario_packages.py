"""Integration tests for the packages test scenarios declare and install."""

import json
import types
from pathlib import Path

import pytest

from tests.conftest import requires_content_repo


def _packages(product, **selectors):
    from content_agent.core.discovery.scenarios import get_scenario_packages

    return get_scenario_packages(product, **selectors)


def _rule(result, rule_id):
    return next(rule for rule in result.rules if rule.rule_id == rule_id)


def _scenario(rule, name):
    return next(scenario for scenario in rule.scenarios if scenario.name == name)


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
        assert [(s.name, s.source) for s in rule.scenarios] == [
            ("package-installed.pass.sh", "template")
        ]

    def test_rules_own_file_replaces_the_templates(self, real_content_repo):
        result = _packages("ubuntu2604", rule_ids=["package_bind_removed"], include_all=True)

        rule = _rule(result, "package_bind_removed")
        installed = [s for s in rule.scenarios if s.name == "package-installed.fail.sh"]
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

        assert not any(s.name.startswith("ubuntu_") for s in rhel.scenarios)
        assert any(s.name.startswith("ubuntu_") for s in ubuntu.scenarios)
        assert rhel.not_applicable > 0
        assert rhel.scenario_count == len(rhel.scenarios)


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

        result = _packages("ubuntu2604", profile_id="cis_level1_server")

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
            "Scenario packages for ubuntu2604 (1 rule ID): rules 1, scenarios that declare "
            "packages 2, that install packages they don't declare 0, packages to install 1"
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
    """Import Automatus's loader from the content tree, or skip.

    Its modules import each other as tests.ssg_test_suite, and this project's
    tests package has that name, so the content tree's tests directory is added
    to the package's path.
    """
    import tests

    content_tests = str(repo_path / "tests")
    if content_tests not in tests.__path__:
        tests.__path__.append(content_tests)
    try:
        from tests.ssg_test_suite import common
        from tests.ssg_test_suite.rule import Scenario
    except Exception as e:
        pytest.skip(f"Automatus's loader can't be imported: {e}")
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
            got = {s.name: sorted(set(s.installs)) for s in rule.scenarios}
            assert got == applies, rule.rule_id
            assert rule.not_applicable == len(expected) - len(applies), rule.rule_id
    finally:
        jinja_expansion._set_environment(ssg.jinja, None)
