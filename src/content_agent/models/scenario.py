"""Models for the packages test scenarios declare and install."""

from enum import StrEnum

from pydantic import BaseModel, Field


class ScenarioSource(StrEnum):
    """Where a test scenario comes from."""

    RULE = "rule"
    TEMPLATE = "template"


class ScenarioPackageInfo(BaseModel):
    """The packages one test scenario declares and installs."""

    name: str = Field(..., description="Scenario file name, such as package-installed.fail.sh")
    source: ScenarioSource = Field(
        ..., description="rule: the rule's tests directory; template: the template's tests"
    )
    packages: list[str] = Field(
        default_factory=list, description="Names in the scenario's '# packages =' header"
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
    scenarios: list[ScenarioPackageInfo] = Field(
        default_factory=list,
        description="Scenarios that declare or install packages, or every one with include_all",
    )


class PackageUse(BaseModel):
    """A package the selected scenarios make Automatus install."""

    package: str = Field(..., description="Package name, after platform_package_overrides")
    rules: list[str] = Field(default_factory=list, description="Rules whose scenarios need it")


class ScenarioError(BaseModel):
    """A rule that failed to load or a scenario that failed to expand."""

    rule_id: str = Field(..., description="Rule identifier")
    scenario: str | None = Field(None, description="Scenario file name, or None for the rule")
    message: str = Field(..., description="Error message")


class ScenarioPackages(BaseModel):
    """The packages test scenarios declare and install, for a product."""

    product: str = Field(..., description="Product the scenarios were expanded for")
    selection: str = Field(..., description="How the rules were selected")
    rules: list[RuleScenarioPackages] = Field(default_factory=list, description="Rules by ID")
    packages: list[PackageUse] = Field(
        default_factory=list, description="Every package in installs, sorted by name"
    )
    unknown_rules: list[str] = Field(
        default_factory=list, description="Requested rule IDs the product has no rule for"
    )
    errors: list[ScenarioError] = Field(default_factory=list, description="Load and expand errors")
