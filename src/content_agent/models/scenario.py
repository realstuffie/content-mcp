"""Models for the packages test scenarios declare and install."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class ScenarioSource(StrEnum):
    """Where a test scenario comes from."""

    RULE = "rule"
    TEMPLATE = "template"


class ScenarioPackageInfo(BaseModel):
    """Test scenarios of one rule that declare and install the same packages."""

    names: list[str] = Field(
        ...,
        description=(
            "Scenario file names, such as package-installed.fail.sh, sorted. Scenarios of a "
            "rule with the same source and package lists share one entry."
        ),
    )
    source: ScenarioSource = Field(
        ..., description="rule: the rule's tests directory; template: the template's tests"
    )
    packages: list[str] = Field(
        default_factory=list, description="Names in the scenarios' '# packages =' header"
    )
    installs: list[str] = Field(
        default_factory=list,
        description=(
            "The packages Automatus installs for the header, after the product's "
            "platform_package_overrides"
        ),
    )
    script_installs: list[str] = Field(
        default_factory=list,
        description=(
            "Packages the scenario's install commands name, parsed from the expanded "
            "script; names from shell variables or sourced files aren't seen"
        ),
    )
    undeclared: list[str] = Field(
        default_factory=list,
        description="Script installs that are in neither packages nor installs",
    )


class RuleScenarioPackages(BaseModel):
    """The scenarios of one rule for a product."""

    rule_id: str = Field(..., description="Rule identifier")
    template: str | None = Field(None, description="The rule's template, if any")
    scenario_count: int = Field(0, description="Scenarios that apply to the product")
    not_applicable: int = Field(
        0, description="Scenarios left out because their '# platform =' doesn't match"
    )
    check_mismatch: int = Field(
        0,
        description=(
            "With datastream: scenarios left out because their '# check =' matches none "
            "of the rule's check types in the data stream"
        ),
    )
    fix_installs: list[str] = Field(
        default_factory=list,
        description=(
            "With datastream: packages the rule's bash fix in the data stream installs, "
            "parsed from its install commands"
        ),
    )
    scenarios: list[ScenarioPackageInfo] = Field(
        default_factory=list,
        description=(
            "Scenarios that declare or install packages, or every one with include_all, "
            "grouped by identical source and package lists"
        ),
    )


class PackageUse(BaseModel):
    """A package the selected scenarios make Automatus install."""

    package: str = Field(..., description="Package name, after platform_package_overrides")
    rules: list[str] = Field(default_factory=list, description="Rules whose scenarios need it")


class DatastreamSource(BaseModel):
    """The built data stream a result was read with."""

    path: str = Field(..., description="Path relative to the content repository")
    built: datetime = Field(..., description="The data stream's modification time, in UTC")
    built_local: datetime = Field(
        ...,
        description=(
            "The same time in the time zone detected on the server, with that zone's UTC "
            "offset at the time"
        ),
    )
    timezone: str = Field(
        ..., description="The detected time zone's name at that time, such as NZDT or UTC"
    )


class ScenarioError(BaseModel):
    """A rule that failed to load or a scenario that failed to expand."""

    rule_id: str = Field(..., description="Rule identifier")
    scenario: str | None = Field(None, description="Scenario file name, or None for the rule")
    message: str = Field(..., description="Error message")


class ScenarioPackages(BaseModel):
    """The packages test scenarios declare and install, for a product."""

    product: str = Field(..., description="Product the scenarios were expanded for")
    selection: str = Field(..., description="How the rules were selected")
    rules: list[RuleScenarioPackages] = Field(
        default_factory=list,
        description=(
            "Rules by ID that have scenarios listed, fix_installs or a check_mismatch, or "
            "every selected rule with include_all"
        ),
    )
    rules_without_packages: int = Field(
        0,
        description="Selected rules left out of rules because they have nothing of these to show",
    )
    packages: list[PackageUse] = Field(
        default_factory=list, description="Every package in installs, sorted by name"
    )
    unknown_rules: list[str] = Field(
        default_factory=list, description="Requested rule IDs the product has no rule for"
    )
    datastream: DatastreamSource | None = Field(
        None, description="The data stream read with datastream, or None"
    )
    not_in_datastream: list[str] = Field(
        default_factory=list,
        description=(
            "With datastream: selected rules the data stream doesn't hold; their scenarios "
            "aren't read"
        ),
    )
    changed_since_build: list[str] = Field(
        default_factory=list,
        description=(
            "With datastream: selected rules in the data stream, listed in rules or not, with "
            "a file outside tests/ modified after the data stream"
        ),
    )
    errors: list[ScenarioError] = Field(default_factory=list, description="Load and expand errors")
