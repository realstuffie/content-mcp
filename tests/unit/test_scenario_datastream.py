"""Tests for reading rules, check types and bash fixes from a built data stream."""

import os
from pathlib import Path

import pytest

from content_agent.core.discovery import build_artifacts
from content_agent.core.discovery.build_artifacts import find_datastream, read_datastream_rules
from content_agent.core.discovery.scenarios import _changed_since, check_matches

DATASTREAM = """<?xml version="1.0" encoding="UTF-8"?>
<ds:data-stream-collection xmlns:ds="http://scap.nist.gov/schema/scap/source/1.2"
    xmlns:xccdf-1.2="http://checklists.nist.gov/xccdf/1.2">
  <ds:component id="scap_org.open-scap_comp_ssg-test-xccdf.xml">
    <xccdf-1.2:Benchmark id="xccdf_org.ssgproject.content_benchmark_TEST">
      <xccdf-1.2:Group id="xccdf_org.ssgproject.content_group_system">
        <xccdf-1.2:Rule id="xccdf_org.ssgproject.content_rule_package_aide_installed">
          <xccdf-1.2:fix system="urn:xccdf:fix:script:ansible">- name: Ensure aide is installed</xccdf-1.2:fix>
          <xccdf-1.2:fix system="urn:xccdf:fix:script:sh">DEBIAN_FRONTEND=noninteractive apt-get install -y "aide"</xccdf-1.2:fix>
          <xccdf-1.2:check system="http://oval.mitre.org/XMLSchema/oval-definitions-5"/>
          <xccdf-1.2:check system="http://scap.nist.gov/schema/ocil/2"/>
        </xccdf-1.2:Rule>
        <xccdf-1.2:Rule id="xccdf_org.ssgproject.content_rule_set_nftables_table">
          <xccdf-1.2:fix system="urn:xccdf:fix:script:sh">family='<xccdf-1.2:sub idref="xccdf_org.ssgproject.content_value_var_nftables_family" use="legacy"/>'
nft create table "$family" filter</xccdf-1.2:fix>
          <xccdf-1.2:check system="http://open-scap.org/page/SCE"/>
        </xccdf-1.2:Rule>
        <xccdf-1.2:Rule id="xccdf_org.ssgproject.content_rule_file_cron_deny_not_exist">
          <xccdf-1.2:check system="http://oval.mitre.org/XMLSchema/oval-definitions-5"/>
        </xccdf-1.2:Rule>
      </xccdf-1.2:Group>
    </xccdf-1.2:Benchmark>
  </ds:component>
</ds:data-stream-collection>
"""


@pytest.fixture
def datastream(tmp_path):
    build_artifacts._datastream_cache.clear()
    path = tmp_path / "build" / "ssg-test-ds.xml"
    path.parent.mkdir()
    path.write_text(DATASTREAM)
    yield path
    build_artifacts._datastream_cache.clear()


class TestReadDatastreamRules:
    def test_rule_ids_without_the_prefix(self, datastream):
        assert set(read_datastream_rules(datastream)) == {
            "package_aide_installed",
            "set_nftables_table",
            "file_cron_deny_not_exist",
        }

    def test_check_types_leave_out_other_systems(self, datastream):
        rules = read_datastream_rules(datastream)

        assert rules["package_aide_installed"].checks == {"oval"}
        assert rules["set_nftables_table"].checks == {"sce"}

    def test_bash_fix_and_not_the_ansible_one(self, datastream):
        fix = read_datastream_rules(datastream)["package_aide_installed"].bash_fix

        assert fix == 'DEBIAN_FRONTEND=noninteractive apt-get install -y "aide"'

    def test_fix_text_around_a_sub_element_is_kept(self, datastream):
        fix = read_datastream_rules(datastream)["set_nftables_table"].bash_fix

        assert fix == "family=''\nnft create table \"$family\" filter"

    def test_rule_without_a_fix(self, datastream):
        assert read_datastream_rules(datastream)["file_cron_deny_not_exist"].bash_fix is None

    def test_result_is_kept_while_the_file_is_unchanged(self, datastream):
        assert read_datastream_rules(datastream) is read_datastream_rules(datastream)

    def test_copy_with_the_old_modification_time_and_size_is_read_again(self, datastream):
        first = read_datastream_rules(datastream)
        old = datastream.stat()

        # Same length, different rule, old mtime put back, as cp -p would
        datastream.write_text(DATASTREAM.replace("set_nftables_table", "set_nftables_other"))
        os.utime(datastream, ns=(old.st_atime_ns, old.st_mtime_ns))
        assert (datastream.stat().st_size, datastream.stat().st_mtime_ns) == (
            old.st_size,
            old.st_mtime_ns,
        )
        second = read_datastream_rules(datastream)

        assert second is not first
        assert "set_nftables_other" in second

    def test_rewritten_file_is_read_again(self, datastream):
        first = read_datastream_rules(datastream)

        datastream.write_text(DATASTREAM.replace("set_nftables_table", "set_nftables_base_chain"))
        second = read_datastream_rules(datastream)

        assert second is not first
        assert "set_nftables_base_chain" in second


class TestFindDatastream:
    @pytest.mark.parametrize(
        "relative", ["build/ssg-ubuntu2604-ds.xml", "build/ubuntu2604/ssg-ubuntu2604-ds.xml"]
    )
    def test_places_the_build_puts_it(self, tmp_path, relative):
        path = tmp_path / relative
        path.parent.mkdir(parents=True)
        path.write_text(DATASTREAM)

        assert find_datastream(tmp_path, "ubuntu2604") == path

    def test_not_built(self, tmp_path):
        assert find_datastream(tmp_path, "ubuntu2604") is None


class TestCheckMatches:
    @pytest.mark.parametrize(
        ("scenario", "rule", "expected"),
        [
            (["any"], frozenset(), True),
            (["sce"], frozenset({"oval"}), False),
            (["sce"], frozenset({"sce"}), True),
            (["oval", "sce"], frozenset({"sce"}), True),
        ],
    )
    def test_matches(self, scenario, rule, expected):
        assert check_matches(scenario, rule) is expected


class TestChangedSince:
    @pytest.fixture
    def rule_dir(self, tmp_path):
        rule_dir = tmp_path / "package_aide_installed"
        (rule_dir / "tests").mkdir(parents=True)
        (rule_dir / "rule.yml").write_text("title: aide\n")
        (rule_dir / "tests" / "installed.pass.sh").write_text("#!/bin/bash\n")
        for path in (rule_dir / "rule.yml", rule_dir / "tests" / "installed.pass.sh"):
            os.utime(path, (1000, 1000))
        return rule_dir

    def test_file_newer_than_the_build(self, rule_dir: Path):
        os.utime(rule_dir / "rule.yml", (3000, 3000))

        assert _changed_since(rule_dir, 2000)

    def test_tests_directory_is_left_out(self, rule_dir: Path):
        os.utime(rule_dir / "tests" / "installed.pass.sh", (3000, 3000))

        assert not _changed_since(rule_dir, 2000)
