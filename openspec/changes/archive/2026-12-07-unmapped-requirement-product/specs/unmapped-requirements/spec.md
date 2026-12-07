## ADDED Requirements

### Requirement: Product of each requirement

Each returned requirement SHALL give in `product` the product whose version of the control file it comes from, as `get_control_rule_index` does: the `product` asked for, or else the product whose `products/<product>/controls` directory holds the file, or null for a global control file.

#### Scenario: Product-specific control file

- **WHEN** `list_unmapped_requirements(control_id="cis_ubuntu2604", product="ubuntu2604")` is called and `cis_ubuntu2604.yml` is in `products/ubuntu2604/controls/`
- **THEN** every returned requirement has `product` `"ubuntu2604"`

#### Scenario: Global control file without a product

- **WHEN** `list_unmapped_requirements(control_id="anssi")` is called and `anssi.yml` is in `controls/`
- **THEN** every returned requirement has `product` null
