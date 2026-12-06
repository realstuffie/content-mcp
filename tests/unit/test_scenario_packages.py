"""Tests for reading the packages test scenarios declare and install."""

import types
from unittest.mock import patch

import pytest

from content_agent.core.discovery.scenarios import (
    ScenarioDiscovery,
    header_values,
    map_packages,
    script_installs,
)
from content_agent.models import ScenarioSource


class TestHeaderValues:
    def test_values_are_split_on_commas_and_stripped(self):
        text = "#!/bin/bash\n# packages = audit ,  aide\n\necho\n"

        assert header_values(text, "packages") == ["audit", "aide"]

    def test_first_header_counts(self):
        text = "# packages = audit\n# packages = aide\n"

        assert header_values(text, "packages") == ["audit"]

    def test_missing_header(self):
        assert header_values("#!/bin/bash\necho\n", "packages") is None

    def test_empty_values_are_dropped(self):
        assert header_values("# packages = audit,\n", "packages") == ["audit"]

    def test_header_needs_its_exact_spacing(self):
        # Automatus reads "# name = value" only
        assert header_values("#packages=audit\n", "packages") is None


class TestMapPackages:
    def test_override_replaces_the_name(self):
        assert map_packages(["audit", "aide"], {"audit": "auditd"}) == ["auditd", "aide"]

    def test_empty_override_keeps_the_name(self):
        assert map_packages(["uefi", "sssd"], {"uefi": None, "sssd": ""}) == ["uefi", "sssd"]

    def test_names_that_map_to_one_package_are_listed_once(self):
        assert map_packages(
            ["shadow", "login_defs"], {"shadow": "login", "login_defs": "login"}
        ) == ["login"]

    def test_without_overrides(self):
        assert map_packages(["audit"], None) == ["audit"]


class TestScriptInstalls:
    @pytest.mark.parametrize(
        "script",
        [
            'if ! rpm -q --quiet "aide" ; then\n    dnf install -y "aide"\nfi\n',
            'DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=60 install -y "aide"\n',
            'zypper install -y "aide"\n',
            "zypper -n in aide\n",
            "yum -y install aide > /dev/null 2>&1\n",
            "/usr/bin/dnf install -y aide\n",
            "apt-get install -y \\\n    aide\n",
        ],
    )
    def test_install_commands(self, script):
        assert script_installs(script) == ["aide"]

    def test_each_command_of_a_chain(self):
        script = "dnf install -y bind9.18 || dnf install -y bind\n"

        assert script_installs(script) == ["bind9.18", "bind"]

    def test_several_packages_once_each(self):
        script = "apt-get install -y ufw nftables\napt-get install -y ufw\n"

        assert script_installs(script) == ["ufw", "nftables"]

    @pytest.mark.parametrize(
        "script",
        [
            "# dnf install -y aide\n",
            "echo 'dnf install -y aide'\n",
            "apt-get remove -y aide\n",
            "dnf module install -y nodejs:18\n",
            'dnf group install -y "Server with GUI"\n',
            'apt-get install -y "$package"\n',
            "dnf install -y /tmp/aide.rpm\n",
            "apt-cache policy aide\n",
            "pip install aide\n",
        ],
    )
    def test_other_commands_are_not_installs(self, script):
        assert script_installs(script) == []


class TestSelectors:
    @pytest.mark.parametrize(
        "selectors",
        [{}, {"rule_ids": ["a"], "template": "package_removed"}],
    )
    def test_exactly_one_selector(self, selectors):
        with patch("content_agent.core.discovery.scenarios.get_content_repository"):
            discovery = ScenarioDiscovery()

        with pytest.raises(ValueError, match="rule_ids, profile_id or template"):
            discovery.get_scenario_packages("rhel9", **selectors)


class TestRuleDirectories:
    @pytest.fixture
    def repo(self, tmp_path):
        for product, root in (("ubuntu2604", "../../linux_os/guide"), ("other", "../../other_os")):
            (tmp_path / "products" / product).mkdir(parents=True)
            (tmp_path / "products" / product / "product.yml").write_text(
                f"product: {product}\nbenchmark_root: {root}\n"
            )
        for rule in ("linux_os/guide/package_aide_installed", "other_os/package_other_installed"):
            (tmp_path / rule).mkdir(parents=True)
            (tmp_path / rule / "rule.yml").write_text("title: t\n")
        with patch("content_agent.core.discovery.scenarios.get_content_repository") as get_repo:
            get_repo.return_value.path = tmp_path
            yield tmp_path

    def test_product_reads_its_own_root(self, repo):
        assert set(ScenarioDiscovery()._rule_dirs("ubuntu2604")) == {"package_aide_installed"}

    def test_product_whose_root_is_missing_has_no_rules(self, repo):
        (repo / "products" / "ubuntu2604" / "product.yml").write_text(
            "product: ubuntu2604\nbenchmark_root: ../../missing\n"
        )

        assert ScenarioDiscovery()._rule_dirs("ubuntu2604") == {}

    def test_product_without_a_root_reads_the_roots_others_name(self, repo):
        # rule_directories() lists the roots product.yml files name, here other's
        (repo / "products" / "ubuntu2604" / "product.yml").write_text("product: ubuntu2604\n")

        assert set(ScenarioDiscovery()._rule_dirs("ubuntu2604")) == {"package_other_installed"}


class TestScenarioFiles:
    """Which of a rule's and its template's test files load, by name."""

    @pytest.fixture
    def discovery(self, tmp_path, monkeypatch):
        template_tests = tmp_path / "template_tests"
        (template_tests / "sub").mkdir(parents=True)
        for relative in ("sub/x.pass.sh", "y.fail.sh", "sub/z.pass.sh", "z.pass.sh"):
            (template_tests / relative).write_text("#!/bin/bash\n")
        tests_dir = tmp_path / "rule" / "tests"
        tests_dir.mkdir(parents=True)
        (tests_dir / "x.pass.sh").write_text("#!/bin/bash\n")
        (tests_dir / "test_config.yml").write_text("{}\n")

        with patch("content_agent.core.discovery.scenarios.get_content_repository"):
            discovery = ScenarioDiscovery()
        files = {
            str(path.relative_to(template_tests)): path
            for path in sorted(template_tests.rglob("*.sh"))
        }
        monkeypatch.setattr(discovery, "_template_files", lambda rule, tests, variables: files)
        rule = types.SimpleNamespace(template={"name": "fake", "vars": {"pkgname": "x"}})
        return discovery, rule, tests_dir, template_tests

    def test_rules_file_replaces_a_nested_template_file_of_the_same_name(self, discovery):
        discovery, rule, tests_dir, template_tests = discovery

        files = discovery._scenario_files(rule, tests_dir, {})

        assert ("x.pass.sh", ScenarioSource.RULE, tests_dir / "x.pass.sh") in files
        assert [name for name, _, _ in files].count("x.pass.sh") == 1

    def test_each_name_once(self, discovery):
        discovery, rule, tests_dir, template_tests = discovery

        files = discovery._scenario_files(rule, tests_dir, {})

        # z.pass.sh sorts after sub/z.pass.sh, so it's the one kept
        assert files == [
            ("x.pass.sh", ScenarioSource.RULE, tests_dir / "x.pass.sh"),
            ("y.fail.sh", ScenarioSource.TEMPLATE, template_tests / "y.fail.sh"),
            ("z.pass.sh", ScenarioSource.TEMPLATE, template_tests / "z.pass.sh"),
        ]

    def test_template_without_vars_loads_no_template_files(self, discovery):
        # As in Automatus's fetch_templated_tests_paths()
        discovery, rule, tests_dir, template_tests = discovery
        rule.template["vars"] = {}

        assert discovery._scenario_files(rule, tests_dir, {}) == [
            ("x.pass.sh", ScenarioSource.RULE, tests_dir / "x.pass.sh")
        ]
