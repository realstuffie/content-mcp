# API Reference

## MCP Resources

Resources provide read-only access to content via URI.

`resources/list` returns the six concrete collection URIs. `resources/templates/list`
returns the six parameterized URI templates shown below. To read a template,
replace its parameters with actual identifiers and call `resources/read`.

Resource responses use `application/json`. Timestamps use ISO 8601 strings.
Missing resources return JSON-RPC error `-32002`, invalid URI routes return
`-32602`, and read or parse failures return `-32603`.

### Products

**List all products**
```
URI: cac://products
Returns: JSON array of ProductSummary objects
```

**Get product details**
```
URI: cac://products/{product_id}
Example: cac://products/rhel9
Returns: ProductDetails object
```

### Rules

**List rules**
```
URI: cac://rules
Returns: JSON array of RuleSearchResult objects (limited to 100)
```

**Get rule details**
```
URI: cac://rules/{rule_id}
Example: cac://rules/sshd_set_idle_timeout
Returns: RuleDetails object
```

### Templates

**List templates**
```
URI: cac://templates
Returns: JSON array of TemplateSummary objects
```

**Get template schema**
```
URI: cac://templates/{template_name}
Example: cac://templates/sshd_lineinfile
Returns: TemplateSchema object
```

### Profiles

**List all profiles**
```
URI: cac://profiles
Returns: JSON array of ProfileSummary objects
```

**Get profile details**
```
URI: cac://profiles/{product}/{profile_id}
Example: cac://profiles/rhel9/ospp
Returns: ProfileDetails object
```

### Controls

**List control frameworks**
```
URI: cac://controls
Returns: JSON array of control framework names
```

### Build Artifacts

**List built products**
```
URI: cac://build
Returns: JSON object with products array and count
```

**Get product build info**
```
URI: cac://build/{product}
Example: cac://build/rhel9
Returns: DatastreamInfo object
```

**Get rendered rule**
```
URI: cac://build/{product}/rules/{rule_id}
Example: cac://build/rhel9/rules/sshd_set_idle_timeout
Returns: RenderedRule object (fully rendered after Jinja processing)
```

## MCP Tools

Tools are invokable actions that perform operations.

Failed lookups and execution errors return tool results with `isError: true`.
The MCP SDK also rejects arguments that do not match the tool's input schema.
A validator that reports invalid YAML still returns `isError: false`, because
the validation call completed. Discovery calls that return usable results with
parse warnings also keep `isError: false`.

### Discovery Tools

#### list_products

List all available products.

**Parameters:** None

**Returns:**
```json
[
  {
    "product_id": "rhel9",
    "name": "Red Hat Enterprise Linux 9",
    "product_type": "rhel",
    "version": "9",
    "description": "Security compliance content for RHEL 9"
  }
]
```

#### get_product_details

Get detailed information about a product.

**Parameters:**
- `product_id` (string, required): Product identifier

**Returns:** ProductDetails object

**Example:**
```json
{
  "product_id": "rhel9",
  "name": "Red Hat Enterprise Linux 9",
  "profiles": ["ospp", "stig", "cis"],
  "benchmark_root": "linux_os/guide",
  "product_dir": "products/rhel9"
}
```

#### search_rules

Search for rules by keyword, product, or severity.

**Parameters:**
- `query` (string, optional): Search query (matches ID, title, description)
- `product` (string, optional): Filter by product ID
- `severity` (string, optional): Filter by severity (low, medium, high, unknown)
- `limit` (integer, optional): Maximum results (default: 50)

**Returns:** Array of RuleSearchResult objects

**Example:**
```json
[
  {
    "rule_id": "sshd_set_idle_timeout",
    "title": "Set SSH Idle Timeout Interval",
    "severity": "medium",
    "description": "Configure SSH to automatically terminate...",
    "products": ["rhel7", "rhel8", "rhel9"],
    "file_path": "linux_os/guide/services/ssh/..."
  }
]
```

#### get_rule_details

Get complete information about a rule. Automatically includes rendered content metadata from build artifacts if available.

**Parameters:**
- `rule_id` (string, required): Rule identifier
- `include_rendered` (boolean, optional): Include rendered content from builds (default: true). Automatically detects and includes info about rendered YAML, OVAL, and remediations.
- `product` (string, optional): Product filter for rendered content. If specified, only includes rendered content for this product.
- `rendered_detail` (string, optional): Detail level for rendered content: "metadata" (default, ~2k tokens — sizes and availability only) or "full" (~18k tokens — includes complete rendered text). Use "full" only when you need to see actual rendered content. Enum: `metadata`, `full`.

**Returns:** RuleDetails object with full metadata, remediations, tests, and optionally rendered build artifact content

#### list_templates

List all available rule templates.

**Parameters:** None

**Returns:** Array of TemplateSummary objects

#### get_template_schema

Get parameter schema for a template.

**Parameters:**
- `template_name` (string, required): Template name

**Returns:** TemplateSchema object with parameter definitions

#### list_profiles

List selectable profiles for a product or all products. Hidden profiles such as
the build's default profile are omitted unless requested.

**Parameters:**
- `product` (string, optional): Filter by product ID
- `include_hidden` (boolean, optional, default false): Include hidden profiles

**Returns:** Array of ProfileSummary objects

Each summary and detail includes `hidden`. A hidden profile contributes rules
to the benchmark or provides a base for inheritance, but does not produce a
selectable XCCDF profile. `get_product_details.profiles` and `cac://profiles`
list only selectable profiles. An explicit detail lookup can still read a
hidden profile. The server reads the `hidden` field and does not infer it from
the filename.

Visibility follows the content build's loader. That loader keeps YAML boolean
scalars as text, so even `hidden: false` is a nonempty value and hides a profile.
An absent, null, empty, or numeric zero value leaves it selectable.

`rule_count` is the number of rules the profile selects once resolved as the
build resolves it: control references such as `cis_ubuntu2604:all:l1_server`
expanded to their rules, `extends` followed, `!rule` entries removed, and
`filter_rules` applied. Selectable profiles are counted from the server's profile
index. The first call that needs it builds the index, about 10 seconds, and later
calls reuse it until a rule, profile, control file or product file changes. Hidden
profiles are resolved when they are listed.

#### get_profile_details

Get detailed information about a profile. `selections` lists the profile's
selections as its file writes them: rule IDs, control references and `!rule`
removals. `rule_count` counts the rules they resolve to, as in `list_profiles`.
The profile is resolved on its own, without the profile index, in well under a
second.

**Parameters:**
- `profile_id` (string, required): Profile identifier
- `product` (string, required): Product identifier

**Returns:** ProfileDetails object

#### get_scenario_packages

List the packages a product's test scenarios declare and install. Scenarios are loaded the way Automatus loads them for the product: the rule's own tests plus its template's, expanded with the test suite's variables. Without `datastream`, a scenario's `# check =` header isn't applied, since the rule's check types come from the data stream. Give exactly one of `rule_ids`, `profile_id` or `template`.

**Parameters:**
- `product` (string, required): Product ID (e.g., "ubuntu2604", "rhel9")
- `rule_ids` (array of strings, optional): Rules to read
- `profile_id` (string, optional): Read the rules this profile selects for the product
- `template` (string, optional): Read the rules that use this template for the product. A rule that picks its template with Jinja2 counts when it picks this one.
- `include_all` (boolean, optional, default: false): List every selected rule and every scenario that applies, not only those with packages to show
- `datastream` (boolean, optional, default: false): Also read the product's built data stream, `build/ssg-<product>-ds.xml` or `build/<product>/ssg-<product>-ds.xml`. An error if neither exists.

**Returns:** ScenarioPackages object

A rule's scenarios with the same source and package lists share one entry in its `scenarios`, which names them in `names`. Each entry lists:
- `packages`: the names in the scenarios' `# packages =` header. Automatus installs them before any scenario runs, and skips a scenario when the test image's repositories lack one.
- `installs`: those names after the product's `platform_package_overrides`, which is what Automatus installs.
- `script_installs`: the packages the scenarios' `dnf`, `yum`, `apt-get`, `apt` or `zypper` install commands name. They're parsed from the expanded script, so packages named by shell variables or installed by sourced files aren't found.
- `undeclared`: script installs in neither `packages` nor `installs`. Where the test image lacks one, the scenario fails in setup instead of being skipped.

`rules` holds the rules that have scenarios listed, `fix_installs` or a `check_mismatch`. The other selected rules are counted in `rules_without_packages`. With `include_all`, every selected rule and every scenario that applies is listed. Scenarios whose `# platform =` doesn't match the product are counted in `not_applicable`, not listed, and `scenario_count` counts the ones that apply. The top-level `packages` lists each package in `installs` once, with the rules that need it. Rule IDs the product has no rule for go in `unknown_rules`, and a rule that fails to load or a scenario that fails to expand goes in `errors`.

With `datastream`, the tool also reads what Automatus reads from the data stream:
- Selected rules the data stream doesn't hold go in `not_in_datastream`, and their scenarios aren't read, since Automatus doesn't test them. With `template`, such a rule is loaded only to check which template it uses for the product.
- A scenario whose `# check =` matches none of the rule's check types in the data stream (`oval` or `sce`) is counted in the rule's `check_mismatch`, not listed, and its packages aren't in the summary.
- Each rule lists `fix_installs`: the packages its bash fix installs, parsed like `script_installs`. A fail scenario runs the fix, so it fails where such a package is missing, whatever the scenario's header says.
- `datastream` gives the file's path and modification time. `built` is in UTC. `built_local` is the same time in the time zone the server detects, from `TZ` or the system, with that zone's UTC offset at the time, and `timezone` is the zone's name. A file built at 09:14 UTC on 2026-11-23 reads `2026-11-23T09:14:59Z` and, on a server in New Zealand, `2026-11-23T22:14:59+13:00` in `NZDT`. `changed_since_build` lists the selected rules in the data stream, in `rules` or not, whose directory has a file outside `tests/` modified after it. Changes to templates, macros or profiles don't count.

**Example** (`rule_ids: ["account_unique_name", "file_cron_deny_not_exist", "firewall_single_service_active"]` for `ubuntu2604`; `account_unique_name`'s scenarios declare and install nothing):
```json
{
  "product": "ubuntu2604",
  "selection": "3 rule IDs",
  "rules": [
    {
      "rule_id": "file_cron_deny_not_exist",
      "template": "file_existence",
      "scenario_count": 2,
      "not_applicable": 0,
      "check_mismatch": 0,
      "fix_installs": [],
      "scenarios": [
        {
          "names": ["dne.pass.sh", "exists.fail.sh"],
          "source": "rule",
          "packages": ["crontabs"],
          "installs": ["cron"],
          "script_installs": [],
          "undeclared": []
        }
      ]
    },
    {
      "rule_id": "firewall_single_service_active",
      "template": null,
      "scenario_count": 3,
      "not_applicable": 0,
      "check_mismatch": 0,
      "fix_installs": [],
      "scenarios": [
        {
          "names": ["multiple.fail.sh", "none.fail.sh", "single.pass.sh"],
          "source": "rule",
          "packages": [],
          "installs": [],
          "script_installs": ["iptables", "nftables", "ufw"],
          "undeclared": ["iptables", "nftables", "ufw"]
        }
      ]
    }
  ],
  "rules_without_packages": 1,
  "packages": [{"package": "cron", "rules": ["file_cron_deny_not_exist"]}],
  "unknown_rules": [],
  "datastream": null,
  "not_in_datastream": [],
  "changed_since_build": [],
  "errors": []
}
```

### Rule Validation

Agents with file access can draft rules directly and submit their YAML for
validation. `generate_rule_boilerplate` and `generate_rule_from_template` are
not advertised in the MCP tool list; their internal code and handlers remain
unmaintained.

#### validate_rule_yaml

Validate rule.yml YAML content.

**Parameters:**
- `rule_yaml` (string, required): YAML content to validate
- `check_references` (boolean, optional): Check reference format (default: true)
- `auto_fix` (boolean, optional): Attempt auto-fixing (default: false)

**Returns:** ValidationResult object

**Example:**
```json
{
  "valid": false,
  "errors": [
    {
      "field": "severity",
      "error": "Invalid severity value 'critical'",
      "line": 5,
      "suggestion": "Use one of: low, medium, high, unknown"
    }
  ],
  "warnings": [],
  "fixes_applied": []
}
```

### Build Artifact Tools

#### list_built_products

List products that have been built and have artifacts available in the build/ directory.

**Parameters:** None

**Returns:** Object with `products` (array of product ID strings) and `count` (integer)

#### get_rendered_rule

Get fully rendered rule content from build directory (after Jinja template processing and variable expansion). Shows the actual content that goes into the datastream.

**Parameters:**
- `product` (string, required): Product identifier (e.g., rhel9, fedora)
- `rule_id` (string, required): Rule identifier

**Returns:** RenderedRule object

**Example:**
```json
{
  "rule_id": "sshd_set_idle_timeout",
  "product": "rhel9",
  "rendered_yaml": "title: Set SSH Idle Timeout...",
  "rendered_oval": "<def-group>...</def-group>",
  "rendered_remediations": {
    "bash": "#!/bin/bash\necho 'ClientAliveInterval 300' >> /etc/ssh/sshd_config"
  },
  "build_path": "build/rhel9/rules/sshd_set_idle_timeout"
}
```

#### get_datastream_info

Get information about a built datastream for a product.

**Parameters:**
- `product` (string, required): Product identifier

**Returns:** DatastreamInfo object

**Example:**
```json
{
  "product": "rhel9",
  "datastream_path": "build/ssg-rhel9-ds.xml",
  "file_size": 10485760,
  "build_time": "2026-01-28T10:32:15Z",
  "profiles_count": 15,
  "rules_count": 450,
  "exists": true
}
```

#### search_rendered_content

Search in rendered build artifacts (useful for finding actual values after template expansion, searching in final content).

**Parameters:**
- `query` (string, required): Search query
- `product` (string, optional): Product filter
- `limit` (integer, optional): Maximum number of results (default: 50)

**Returns:** Array of RenderSearchResult objects

### Control File Tools

#### parse_policy_document

Parse security policy document (PDF, Markdown, HTML, or text) and extract requirements with exact text preservation.

**Parameters:**
- `source` (string, required): Path to file or URL of policy document
- `document_type` (string, required): Document type. Enum: `pdf`, `markdown`, `text`, `html`.
- `requirement_id` (string, optional): Extract only the section matching this requirement ID (e.g., `R34`, `1.1.1.1`, `RHEL-09-171011`). Uses word-boundary matching to avoid partial matches. When omitted, returns the full document.

**Returns:** ParsedDocument object with sections hierarchy and extracted requirements. When `requirement_id` is provided, sections are filtered to the matching section only. If no match is found, sections is empty and `metadata.requirement_not_found` contains the searched ID.

#### generate_control_files

Generate control file structure from extracted requirements. Use `inline` format for a single monolithic file or `directory` format for a parent file with individual requirement files.

**Parameters:**
- `policy_id` (string, required): Policy identifier
- `policy_title` (string, required): Policy title
- `format` (string, required): Output format. `"inline"`: single file with all requirements in a controls list. `"directory"`: parent file with `controls_dir` referencing individual requirement files. Enum: `inline`, `directory`.
- `requirements_json` (string, required): JSON string of extracted requirements. Format: `{"requirements": [{"id": "...", "title": "...", "description": "...", "section": "..."}]}` or just the array.
- `source_document` (string, optional): Source document path or URL
- `version` (string, optional): Version string (e.g., "v3r1", "1.0")
- `levels` (array of strings, optional): Compliance levels (e.g., ["high", "medium", "low"])
- `product` (string, optional): Product ID; generates into `products/<product>/controls/` instead of `controls/`

**Returns:** ControlGenerationResult object

**Example:**
```json
{
  "policy_id": "nist_800_53",
  "parent_file_path": "controls/nist_800_53.yml",
  "requirement_files": ["controls/nist_800_53/ac-2.yml", "controls/nist_800_53/ac-3.yml"],
  "total_requirements": 2,
  "sections": ["access_control"],
  "success": true,
  "errors": [],
  "warnings": []
}
```

#### validate_control_file

Validate control file YAML syntax, structure, and rule references.

**Parameters:**
- `control_file_path` (string, required): Path to control file

**Returns:** ControlValidationResult object

#### review_control_generation

Review generated control files with validation, text comparison, and AI suggestions.

**Parameters:**
- `control_file_path` (string, required): Path to generated control file
- `generate_suggestions` (boolean, optional): Whether to generate AI rule suggestions (default: true)

**Returns:** Formatted review report with validation results, text comparisons, and rule suggestions

#### list_controls

List available control frameworks.

**Parameters:**
- `product` (string, optional): Product ID to scope to product-specific controls (e.g., "rhel9"). When set, scans both global `controls/` and `products/<product>/controls/` with override semantics.

**Returns:** Object with `controls` (array of control framework ID strings) and `count` (integer)

#### get_control_details

Get detailed information about a control framework.

**Parameters:**
- `control_id` (string, required): Control framework identifier
- `product` (string, optional): Product ID to scope to product-specific controls

**Returns:** ControlFile object with full requirements list

#### get_control_stats

Get aggregate requirement statistics for a control file. Returns pre-computed counts by status and mapped/unmapped tallies, avoiding unreliable manual counting.

**Parameters:**
- `control_id` (string, required): Control framework identifier
- `product` (string, optional): Product ID to scope to product-specific controls

**Returns:** ControlStats object with total, by_status, mapped, and unmapped counts

#### search_control_requirements

Search within control files for specific requirements.

**Parameters:**
- `query` (string, required): Search query (matches title, description, ID)
- `control_id` (string, optional): Control framework to search within
- `product` (string, optional): Product ID to scope to product-specific controls

**Returns:** Array of ControlRequirement objects

#### get_control_rule_index

Build a complete index of all requirements and rule mappings across all control frameworks. Useful for cross-framework rule discovery.

**Parameters:**
- `include_unmapped` (boolean, optional): Include requirements without rule mappings (default: true)
- `control_ids` (array of strings, optional): List of control framework IDs to index (default: all)
- `product` (string, optional): Product ID to scope to product-specific controls

**Returns:** ControlRuleIndex object

#### find_similar_requirements

Find requirements with similar text across all control frameworks using text similarity. Useful for discovering how different frameworks address the same security concern.

**Parameters:**
- `requirement_text` (string, required): Requirement text to search for similar requirements
- `min_similarity` (number, optional): Minimum similarity score 0.0–1.0 (default: 0.2)
- `max_results` (integer, optional): Maximum number of results (default: 20)
- `exclude_control_id` (string, optional): Control framework to exclude from results
- `product` (string, optional): Product ID to scope to product-specific controls

**Returns:** Array of SimilarRequirement objects

#### get_rule_product_availability

Check which products include a given rule, via identifiers, profile selections, and build artifacts. Useful for cross-product compliance analysis.

**Parameters:**
- `rule_id` (string, required): Rule identifier

**Returns:** RuleProductAvailability object

`products_in_profiles` lists only selectable profiles. Product-filtered rule
searches still include rules contributed by hidden profiles to the benchmark.

`has_build_artifacts` contains only the built products checked for this rule.
An entry is true when the server can load
`build/<product>/rules/<rule_id>.json`. OVAL or remediation files alone do not
make it true. False means no rendered rule JSON was found. An omitted product
has no reported result. This field does not report whether a datastream exists.

#### get_requirement_file_path

Resolve the filesystem path for a specific requirement in a control file. Handles both inline (monolithic YAML) and directory-based (controls_dir) formats.

**Parameters:**
- `control_id` (string, required): Control framework identifier (e.g., "anssi", "srg_gpos")
- `requirement_id` (string, required): Requirement identifier (e.g., "R1", "SRG-OS-000001-GPOS-00001")
- `product` (string, optional): Product ID to scope to product-specific controls

**Returns:** RequirementFilePath object

**Example:**
```json
{
  "control_id": "srg_gpos",
  "requirement_id": "SRG-OS-000001-GPOS-00001",
  "file_path": "/path/to/content/controls/srg_gpos/SRG-OS-000001-GPOS-00001.yml",
  "format": "directory",
  "exists": true
}
```

#### update_requirement_rules

Update the rules list and status for a specific requirement in a control file. Handles both inline (monolithic YAML) and directory-based (controls_dir) formats. Preserves Jinja2 templating, comments, and formatting.

**Parameters:**
- `control_id` (string, required): Control framework identifier (e.g., "anssi", "srg_gpos")
- `requirement_id` (string, required): Requirement identifier (e.g., "R1", "SRG-OS-000001-GPOS-00001")
- `rules` (array of strings, required): Rule IDs to set for this requirement (replaces existing rules)
- `status` (string, optional): Status to set (default: "automated"). Enum: `automated`, `partially_automated`, `manual`, `not_applicable`, `pending`
- `product` (string, optional): Product ID to scope to product-specific controls

**Returns:** ControlUpdateResult object

**Example:**
```json
{
  "file_path": "/path/to/content/controls/anssi.yml",
  "requirements_added": 0,
  "requirements_updated": 1,
  "requirements_unchanged": 0,
  "success": true,
  "errors": []
}
```

#### list_unmapped_requirements

List requirements in a control file that need rule mappings. Returns requirements filtered by status, defaulting to "pending". Lighter than `get_control_details` when you only need the work queue.

**Parameters:**
- `control_id` (string, required): Control framework identifier (e.g., "anssi", "srg_gpos")
- `status_filter` (array of strings, optional): Status values to include (default: `["pending"]`). Common values: pending, manual, partial, does not meet
- `product` (string, optional): Product ID to scope to product-specific controls

**Returns:** Array of IndexedRequirement objects (includes requirements matching status filter OR with empty rules lists)

**Example:**
```json
[
  {
    "control_id": "anssi",
    "requirement_id": "R1",
    "title": "Minimize installed services",
    "description": "Only install strictly necessary services...",
    "rules": [],
    "status": "pending",
    "levels": ["minimal"]
  }
]
```

## Data Models

### ProductSummary

```typescript
{
  product_id: string;
  name: string;
  product_type: string;
  version?: string;
  description?: string;
}
```

### ProductDetails

```typescript
{
  product_id: string;
  name: string;
  product_type: string;
  version?: string;
  description?: string;
  profiles: string[];
  benchmark_root: string;
  product_dir: string;
  cpe?: string;
  stats?: ProductStats;
  last_modified?: string;
}
```

### RuleSearchResult

```typescript
{
  rule_id: string;
  title: string;
  severity: string;
  description?: string;
  products: string[];
  file_path: string;
}
```

### RuleDetails

```typescript
{
  rule_id: string;
  title: string;
  description: string;
  rationale?: string;
  severity: string;
  identifiers: RuleIdentifiers;
  references: RuleReferences;
  products: string[];
  platforms: string[];
  remediations: Record<string, boolean>;
  checks: Record<string, boolean>;
  test_scenarios: string[];
  file_path: string;
  rule_dir: string;
  last_modified?: string;
  template?: Record<string, string>;
}
```

### ValidationResult

```typescript
{
  valid: boolean;
  errors: ValidationError[];
  warnings: ValidationError[];
  fixes_applied: string[];
}
```

### ScaffoldingResult

```typescript
{
  success: boolean;
  rule_id: string;
  rule_dir: string;
  message: string;
  files_created: string[];
  validation?: ValidationResult;
}
```

### RenderedRule

```typescript
{
  rule_id: string;
  product: string;
  rendered_yaml?: string;
  rendered_oval?: string;
  rendered_remediations: Record<string, string>;
  build_path: string;
}
```

### DatastreamInfo

```typescript
{
  product: string;
  datastream_path: string;
  file_size: number;
  build_time?: string;
  profiles_count: number;
  rules_count: number;
  exists: boolean;
}
```

### RenderSearchResult

```typescript
{
  rule_id: string;
  product: string;
  match_type: string;
  match_snippet: string;
  file_path: string;
}
```

### ParsedDocument

```typescript
{
  title: string;
  sections: DocumentSection[];
  requirements: ExtractedRequirement[];
  metadata: Record<string, any>;
  source_path?: string;
  source_type: "pdf" | "markdown" | "text" | "html";
  parsed_at: string;
}
```

### ControlFile

```typescript
{
  id: string;
  title: string;
  policy?: string;
  version?: string;
  source?: string;
  controls_dir?: string;
  description?: string;
  source_document?: string;
  includes: string[];
  controls: ControlRequirement[];
  levels?: ControlLevel[];
  metadata: Record<string, any>;
}
```

### ControlRequirement

```typescript
{
  id: string;
  title: string;
  description: string;
  rules: string[];
  related_rules: string[];
  status: "automated" | "partially_automated" | "manual" | "not_applicable" | "pending";
  references: Record<string, string[]>;
  notes?: string;
  levels: string[];
  section?: string;
}
```

### ControlStats

```typescript
{
  control_id: string;
  title: string;
  total: number;
  by_status: Record<string, number>;
  mapped: number;
  unmapped: number;
}
```

### IndexedRequirement

```typescript
{
  control_id: string;
  requirement_id: string;
  title: string;
  description: string;
  rules: string[];
  status: string;
  levels: string[];
}
```

### ControlRuleIndex

```typescript
{
  total_controls: number;
  total_requirements: number;
  total_mapped_rules: number;
  requirements: IndexedRequirement[];
}
```

### SimilarRequirement

```typescript
{
  control_id: string;
  requirement_id: string;
  title: string;
  description: string;
  rules: string[];
  similarity_score: number;
  matching_terms: string[];
}
```

### RuleProductAvailability

```typescript
{
  rule_id: string;
  products_with_identifiers: string[];
  products_in_profiles: Record<string, string[]>;
  platforms: string[];
  template?: Record<string, any>;
  has_build_artifacts: Record<string, boolean>;
}
```

### ScenarioPackages

```typescript
{
  product: string;
  selection: string;
  rules: {
    rule_id: string;
    template: string | null;
    scenario_count: number;
    not_applicable: number;
    check_mismatch: number;   // with datastream
    fix_installs: string[];   // with datastream
    scenarios: {
      names: string[];
      source: "rule" | "template";
      packages: string[];
      installs: string[];
      script_installs: string[];
      undeclared: string[];
    }[];
  }[];
  rules_without_packages: number;
  packages: { package: string; rules: string[] }[];
  unknown_rules: string[];
  datastream: { path: string; built: string; built_local: string; timezone: string } | null;  // with datastream
  not_in_datastream: string[];
  changed_since_build: string[];
  errors: { rule_id: string; scenario: string | null; message: string }[];
}
```

### RequirementFilePath

```typescript
{
  control_id: string;
  requirement_id: string;
  file_path: string;
  format: "inline" | "directory";
  exists: boolean;
}
```

### ControlGenerationResult

```typescript
{
  policy_id: string;
  parent_file_path: string;
  requirement_files: string[];
  total_requirements: number;
  sections: string[];
  success: boolean;
  errors: string[];
  warnings: string[];
}
```

### ControlValidationResult

```typescript
{
  valid: boolean;
  errors: string[];
  warnings: string[];
  file_path?: string;
}
```

### RuleSuggestion

```typescript
{
  rule_id: string;
  confidence: number;
  reasoning: string;
  match_type: "exact_ref" | "keyword" | "semantic" | "description";
  metadata: Record<string, any>;
}
```

## Error handling

Tool execution failures return MCP content with `isError: true`:

```json
{
  "content": [
    {
      "type": "text",
      "text": "Tool execution failed: Product not found: missing"
    }
  ],
  "isError": true
}
```

The SDK rejects arguments that do not match a tool's JSON Schema. A completed
validation call reports invalid content in its normal result, with `valid: false`
and `isError: false`. Resource reads use the JSON-RPC error codes described above.

## Usage Examples

### Example 1: Find SSH Rules

```javascript
// Search for SSH-related rules
search_rules({
  query: "ssh timeout",
  severity: "medium",
  limit: 10
})

// Get details for a specific rule
get_rule_details({
  rule_id: "sshd_set_idle_timeout"
})
```

### Example 2: Validate a Rule Draft

```javascript
// Validate YAML drafted by an agent or contributor
validate_rule_yaml({
  rule_yaml: "title: Set SSH MaxAuthTries\ndescription: Configure maximum authentication attempts\nseverity: medium\n",
  check_references: true
})
```

### Example 3: Explore Products

```javascript
// List all products
list_products()

// Get details for RHEL 9
get_product_details({
  product_id: "rhel9"
})

// List profiles for RHEL 9
list_profiles({
  product: "rhel9"
})
```
