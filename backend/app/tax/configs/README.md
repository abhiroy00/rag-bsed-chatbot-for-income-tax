# Tax configurations

No slabs, rates or limits are shipped here on purpose. Rates for tax year 2026-27 under the Income-tax Act, 2025
must be copied from the official Act / Finance Act text and CBDT notifications by an authorised person.

Create `<tax_year>.json` (e.g. `2026-27.json`) following `TEMPLATE.json`, fill `source_reference`,
and only then set `"verified": true`. The calculator refuses to run on unverified configurations.
Configurations can also be stored in the `tax_configurations` database table.
