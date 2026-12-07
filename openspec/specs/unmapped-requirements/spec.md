## MODIFIED Requirements

### Requirement: Filter by pending status by default

The tool SHALL accept an optional `product` parameter. It SHALL resolve the control file using product-aware discovery (global + product-specific directories with override semantics) when `product` is provided. The tool SHALL return requirements with `status` matching the filter, defaulting to `["pending"]` when no `status_filter` is provided.

#### Scenario: Default pending filter

- **WHEN** `list_unmapped_requirements(control_id="test")` is called without `status_filter` and the control has requirements with statuses "pending", "automated", and "manual"
- **THEN** only requirements with `status="pending"` are returned

#### Scenario: Unmapped requirements from product-specific control

- **WHEN** `list_unmapped_requirements(control_id="cis_rhel9", product="rhel9")` is called and `cis_rhel9.yml` exists in `products/rhel9/controls/`
- **THEN** the unmapped requirements SHALL be computed from the product-specific control file

### Requirement: Include empty-rules requirements

The tool SHALL include requirements with an empty rules list regardless of their status, even if the status does not match the filter.

#### Scenario: Automated status but empty rules

- **WHEN** a requirement has `status="automated"` but `rules=[]` and the default filter `["pending"]` is active
- **THEN** the requirement is included in the results

### Requirement: Custom status filter

The tool SHALL accept an optional `status_filter` parameter to override the default. When provided, requirements matching any of the listed statuses (or with empty rules) SHALL be returned.

#### Scenario: Multiple status filter

- **WHEN** `list_unmapped_requirements(control_id="test", status_filter=["manual", "pending"])` is called
- **THEN** requirements with `status="manual"` or `status="pending"` or `rules=[]` are returned

### Requirement: Product of each requirement

Each returned requirement SHALL give in `product` the product whose version of the control file it comes from, as `get_control_rule_index` does: the `product` asked for, or else the product whose `products/<product>/controls` directory holds the file, or null for a global control file.

#### Scenario: Product-specific control file

- **WHEN** `list_unmapped_requirements(control_id="cis_ubuntu2604", product="ubuntu2604")` is called and `cis_ubuntu2604.yml` is in `products/ubuntu2604/controls/`
- **THEN** every returned requirement has `product` `"ubuntu2604"`

#### Scenario: Global control file without a product

- **WHEN** `list_unmapped_requirements(control_id="anssi")` is called and `anssi.yml` is in `controls/`
- **THEN** every returned requirement has `product` null

### Requirement: Return None for nonexistent control

The tool SHALL return `None` when the control file does not exist in any of the resolved directories.

#### Scenario: Control not found

- **WHEN** `list_unmapped_requirements(control_id="nonexistent")` is called
- **THEN** the tool returns `None`

### Requirement: Return empty list when all mapped

The tool SHALL return an empty list when the control exists but all requirements are fully mapped and have a non-matching status.

#### Scenario: All requirements mapped

- **WHEN** all requirements have `status="automated"` and non-empty `rules` lists, with the default filter
- **THEN** the tool returns `[]`

### Requirement: Truncate descriptions

The tool SHALL truncate requirement descriptions to 300 characters, consistent with `get_control_rule_index`.

#### Scenario: Long description truncated

- **WHEN** a requirement has a description longer than 300 characters
- **THEN** the returned `IndexedRequirement` has `description` truncated to 300 characters

### Requirement: MCP tool interface

The tool SHALL be exposed as an MCP tool named `list_unmapped_requirements` with required parameter `control_id` (string), optional parameter `status_filter` (array of strings), and optional parameter `product` (string).

#### Scenario: MCP tool returns results

- **WHEN** the MCP tool is called with a valid `control_id`
- **THEN** the response includes a count summary and JSON array of `IndexedRequirement` objects

#### Scenario: MCP tool returns error for not found

- **WHEN** the MCP tool is called with a nonexistent `control_id`
- **THEN** the response includes a text message indicating the control was not found
