"""Tests for counting the rules profiles select once resolved."""

from unittest.mock import MagicMock, patch

from content_agent.models import DiscoveryResult, ProfileDetails, ProfileSummary


def _summary(profile_id: str, hidden: bool = False) -> ProfileSummary:
    return ProfileSummary(
        profile_id=profile_id, title=profile_id, product="ubuntu2604", hidden=hidden
    )


class TestListProfilesRuleCounts:
    def test_counts_come_from_the_resolved_profiles(self):
        from content_agent.core.discovery import profiles

        listed: DiscoveryResult[ProfileSummary] = DiscoveryResult()
        listed.items = [_summary("cis_level1_server"), _summary("default", hidden=True)]
        rules = MagicMock()
        rules.profile_rule_counts.return_value = {
            ("ubuntu2604", "cis_level1_server"): 442,
            ("ubuntu2604", "default"): 7,
        }
        with (
            patch.object(profiles.ProfileDiscovery, "__init__", return_value=None),
            patch.object(profiles.ProfileDiscovery, "list_profiles", return_value=listed),
            patch("content_agent.core.discovery.rules.RuleDiscovery", return_value=rules),
        ):
            result = profiles.list_profiles("ubuntu2604", include_hidden=True)

        assert [p.rule_count for p in result.items] == [442, 7]
        # Only hidden profiles are resolved one by one
        assert list(rules.profile_rule_counts.call_args.args[0]) == [("ubuntu2604", "default")]

    def test_profile_that_selects_nothing_counts_zero(self):
        from content_agent.core.discovery import profiles

        listed: DiscoveryResult[ProfileSummary] = DiscoveryResult()
        listed.items = [_summary("empty")]
        rules = MagicMock()
        rules.profile_rule_counts.return_value = {}
        with (
            patch.object(profiles.ProfileDiscovery, "__init__", return_value=None),
            patch.object(profiles.ProfileDiscovery, "list_profiles", return_value=listed),
            patch("content_agent.core.discovery.rules.RuleDiscovery", return_value=rules),
        ):
            result = profiles.list_profiles("ubuntu2604")

        assert result.items[0].rule_count == 0


class TestProfileDetailsRuleCount:
    def test_count_comes_from_the_resolved_profile(self):
        from content_agent.core.discovery import profiles

        details = ProfileDetails(
            profile_id="cis_level1_server",
            title="CIS",
            description="",
            product="ubuntu2604",
            selections=["cis_ubuntu2604:all:l1_server"],
            file_path="products/ubuntu2604/profiles/cis_level1_server.profile",
        )
        rules = MagicMock()
        rules.rules_in_profile.return_value = {f"rule_{i}" for i in range(442)}
        with (
            patch.object(profiles.ProfileDiscovery, "__init__", return_value=None),
            patch.object(profiles.ProfileDiscovery, "get_profile_details", return_value=details),
            patch("content_agent.core.discovery.rules.RuleDiscovery", return_value=rules),
        ):
            result = profiles.get_profile_details("cis_level1_server", "ubuntu2604")

        assert result is not None
        assert result.rule_count == 442
        assert result.selections == ["cis_ubuntu2604:all:l1_server"]


class TestProfileRuleCountsFromTheIndex:
    def test_selectable_from_the_index_and_hidden_resolved(self):
        from content_agent.core.discovery.rules import RuleDiscovery

        with patch("content_agent.core.discovery.rules.get_content_repository"):
            discovery = RuleDiscovery()
        index = {
            "rule_a": [("ubuntu2604", "cis_level1_server"), ("ubuntu2604", "cis_level2_server")],
            "rule_b": [("ubuntu2604", "cis_level2_server")],
        }
        resolver = MagicMock()
        resolver.resolve_profile.return_value = {"rule_a", "rule_b", "rule_c"}
        with (
            patch.object(discovery, "_ensure_profile_rule_index", return_value=index),
            patch.object(discovery, "_profile_resolver", return_value=resolver),
            patch("content_agent.core.discovery.profiles.ProfileDiscovery"),
        ):
            counts = discovery.profile_rule_counts([("ubuntu2604", "default")])

        assert counts == {
            ("ubuntu2604", "cis_level1_server"): 1,
            ("ubuntu2604", "cis_level2_server"): 2,
            ("ubuntu2604", "default"): 3,
        }
        resolver.resolve_profile.assert_called_once_with("ubuntu2604", "default")
