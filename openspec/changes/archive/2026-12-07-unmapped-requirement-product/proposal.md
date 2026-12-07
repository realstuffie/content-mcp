## Why

`list_unmapped_requirements` returned `"product": null` on every requirement, even with `product: "ubuntu2604"` for `cis_ubuntu2604`, whose file is in `products/ubuntu2604/controls/`. It loaded the right file, but never set the field. `get_control_rule_index` sets it on the same model, so the two tools disagreed about the same requirement.

## What changes

- `list_unmapped_requirements` sets `product` the way `get_control_rule_index` does: the product asked for, or else the product whose controls directory holds the file, or null for a global file.
- Both tools take the value from one function.

## Impact

- **Affected code**: `core/discovery/controls.py`.
- **Results**: `product` is no longer null for product-specific control files. Which requirements are returned doesn't change.
