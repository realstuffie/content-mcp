"""Profile data models."""

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class ProfileSummary(BaseModel):
    """Summary information about a profile."""

    profile_id: str = Field(..., description="Profile identifier")
    title: str = Field(..., description="Profile title")
    description: str | None = Field(None, description="Profile description")
    product: str = Field(..., description="Product this profile belongs to")
    hidden: bool = Field(False, description="Build-only profile, omitted from selectable profiles")
    rule_count: int | None = Field(
        None,
        description=(
            "Number of rules the profile selects once resolved: control references "
            "expanded, extends followed, !rule entries removed, filter_rules applied"
        ),
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "profile_id": "ospp",
                "title": "Protection Profile for General Purpose Operating Systems",
                "description": "This profile reflects mandatory configuration...",
                "product": "rhel9",
                "rule_count": 156,
            }
        },
    )


class ProfileDetails(BaseModel):
    """Detailed information about a profile."""

    profile_id: str = Field(..., description="Profile identifier")
    title: str = Field(..., description="Profile title")
    description: str = Field(..., description="Full description")
    product: str = Field(..., description="Product identifier")
    hidden: bool = Field(False, description="Build-only profile, omitted from selectable profiles")
    extends: str | None = Field(None, description="Parent profile if this extends another")
    selections: list[str] = Field(
        default_factory=list,
        description=(
            "Selections as the profile file writes them: rule IDs, control references "
            "such as cis_ubuntu2604:all:l1_server, and !rule removals"
        ),
    )
    variables: dict[str, str] = Field(
        default_factory=dict, description="Profile-specific variable values"
    )
    file_path: str = Field(..., description="Path to profile file")
    rule_count: int | None = Field(
        None,
        description=(
            "Number of rules the profile selects once resolved: control references "
            "expanded, extends followed, !rule entries removed, filter_rules applied"
        ),
    )
    control_file: str | None = Field(
        None, description="Control file if profile is based on controls"
    )
    filter_rules: str | None = Field(
        None,
        description="Expression the build uses to keep only some selected rules, "
        "such as '\"ocp4-node\" not in platform'",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "profile_id": "ospp",
                "title": "Protection Profile for General Purpose Operating Systems",
                "description": "This profile reflects mandatory configuration...",
                "product": "rhel9",
                "extends": None,
                "selections": ["sshd_set_idle_timeout", "accounts_password_minlen"],
                "variables": {"var_sshd_idle_timeout_value": "300"},
                "file_path": "products/rhel9/profiles/ospp.profile",
                "rule_count": 156,
                "control_file": "controls/ospp.yml",
            }
        },
    )


class TemplateSummary(BaseModel):
    """Summary information about a template."""

    name: str = Field(..., description="Template name")
    description: str | None = Field(None, description="Template description")
    language: str = Field(..., description="Template language (jinja2, etc.)")
    category: str | None = Field(None, description="Template category")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "sshd_lineinfile",
                "description": "Template for SSH daemon configuration options",
                "language": "jinja2",
                "category": "ssh",
            }
        },
    )


class TemplateParameter(BaseModel):
    """Template parameter definition."""

    name: str = Field(..., description="Parameter name")
    type: str = Field(..., description="Parameter type")
    required: bool = Field(..., description="Whether parameter is required")
    description: str | None = Field(None, description="Parameter description")
    default: str | None = Field(None, description="Default value")
    options: list[str] | None = Field(
        None, description="Valid options if parameter has enumerated values"
    )
    used_by_rules: int | None = Field(
        None,
        description="Rules that set this parameter, counting product overrides such as name@rhel9",
    )


class TemplateSchema(BaseModel):
    """Schema definition for a template."""

    name: str = Field(..., description="Template name")
    description: str | None = Field(None, description="Template description")
    parameters: list[TemplateParameter] = Field(
        default_factory=list, description="Template parameters"
    )
    supported_languages: list[str] = Field(
        default_factory=list,
        description="Languages the template generates, from its template.yml",
    )
    used_by_rules: int = Field(0, description="Rules that use this template")
    example_rule: str | None = Field(None, description="Rule that example_usage comes from")
    example_usage: dict[str, Any] | None = Field(
        None, description="The vars of a real rule that uses this template"
    )
    documentation: str | None = Field(
        None, description="Template reference documentation from template_reference.md"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "sshd_lineinfile",
                "description": "Template for SSH daemon configuration options",
                "parameters": [
                    {
                        "name": "parameter",
                        "type": "string",
                        "required": True,
                        "description": "SSH configuration parameter name",
                    },
                    {
                        "name": "value",
                        "type": "string",
                        "required": True,
                        "description": "Expected value for the parameter",
                    },
                ],
                "example_usage": {
                    "parameter": "ClientAliveInterval",
                    "value": "300",
                },
            }
        },
    )


class ScaffoldingResult(BaseModel):
    """Result of scaffolding operation."""

    success: bool = Field(..., description="Whether operation succeeded")
    rule_id: str = Field(..., description="Rule identifier")
    files_created: list[str] = Field(default_factory=list, description="Files that were created")
    rule_dir: str = Field(..., description="Path to rule directory")
    message: str = Field(..., description="Success or error message")
    validation: Optional["ValidationResult"] = Field(  # Forward reference
        None, description="Validation result if validation was performed"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "rule_id": "sshd_max_auth_tries",
                "files_created": [
                    "linux_os/guide/services/ssh/ssh_server/sshd_max_auth_tries/rule.yml",
                    "linux_os/guide/services/ssh/ssh_server/sshd_max_auth_tries/bash/",
                    "linux_os/guide/services/ssh/ssh_server/sshd_max_auth_tries/ansible/",
                ],
                "rule_dir": "linux_os/guide/services/ssh/ssh_server/sshd_max_auth_tries",
                "message": "Rule scaffolding created successfully",
            }
        },
    )


# Import at end to avoid circular import
from content_agent.models.rule import ValidationResult

ScaffoldingResult.model_rebuild()
