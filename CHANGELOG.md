# Changelog

All notable changes to the **Open Lakehouse Contract (OLC)** are documented here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---
## [0.40.0] — 2026-12-15

### Added

- **registry**: Retention.source states how long the source system keeps a record

### Documentation

- Update changelog for v0.39.0
## [0.39.0] — 2026-12-15

### Added

- **compliance**: Contract-level erasure.subject_id_column names the field that identifies the person
## [0.38.1] — 2026-12-14

### Documentation

- The site opens bright by default, dark is a choice
- Update changelog for v0.38.0

### Fixed

- **models**: Domain owner roles, the DPO sign-off and run record formats are part of the registry standard
## [0.38.0] — 2026-12-13

### Added

- **models**: Record matching, shared conditions, document line items and four severity levels

### Documentation

- Update changelog for v0.37.1
## [0.37.1] — 2026-12-05

### Documentation

- Update changelog for v0.37.0
## [0.37.0] — 2026-11-28

### Added

- **models**: Transformation.deduplicate.superseded (drop|keep) - keep writes losing rows to superseded_{table}

### Documentation

- Update changelog for v0.36.2
## [0.36.2] — 2026-11-27

### Added

- **models**: Value_names on fields: other words per allowed value (meaning only; accepted_values unchanged)
## [0.36.1] — 2026-11-27

### Fixed

- **source-options**: Declare kafka workers (parallel stream sinks per topic, 1-16)
## [0.36.0] — 2026-11-27

### Added

- **metrics**: Structured metrics (aggregation, expr, filter, ratio) with one rule and SQL generator
- **models**: Downstream feeds and source system kinds and formats in the registry
## [0.35.1] — 2026-11-19

### CI/CD

- Create a GitHub Release after each PyPI publish

### Documentation

- Update changelog for v0.35.0

### Fixed

- **spec**: Primary_key is not null, empty-WHERE dataset rules pass, NULL scope groups, merge keeps absent columns
## [0.35.0] — 2026-11-19

### Added

- Format: database keys, quarantine_scope, and gold-table metrics

### Documentation

- Update changelog for v0.34.0
## [0.34.0] — 2026-11-18

### Added

- Quality.on_dataset_failure (continue | stop | quarantine)

### Documentation

- Update changelog for v0.33.1
## [0.33.1] — 2026-11-18

### Documentation

- Update changelog for v0.33.0

### Fixed

- **agents**: Recommend deduplicate, not the deprecated deduplicate_by_latest
## [0.33.0] — 2026-11-18

### Added

- **agents**: Olc guide + olc reference; short, complete agent guide in every skill file
- Quarantine and run log to a database (dlt_destination on quarantine and system metadata)

### Documentation

- **skills**: Writing quarantine and run log to a database
- Update changelog for v0.32.0
## [0.32.0] — 2026-11-18

### Documentation

- Update changelog for v0.31.2
## [0.31.2] — 2026-11-16

### Documentation

- **business-map**: Business Map reference and agent guidance for concepts, entity and identifies
- **llms**: Include the Business Map reference
- Update changelog for v0.31.1
## [0.31.1] — 2026-11-01

### Fixed

- **registry**: Standard keys for the layout Studio writes and runtimes read
## [0.31.0] — 2026-10-31

### Added

- **post_ingestion**: On_error moves files that failed to read; archive_path is a root

### CI/CD

- Run Python 3.9 on ubuntu-24.04; profiling block test uses unittest

### Documentation

- Update changelog for v0.30.0
## [0.30.0] — 2026-10-29

### Added

- Profiling block on contracts; business map fields

### Documentation

- Update changelog for v0.29.1
## [0.29.1] — 2026-10-28

### Documentation

- Update changelog for v0.29.0

### Fixed

- **docs**: README links work on PyPI (point at olc.lakelogic.io pages)
## [0.29.0] — 2026-10-28

### Added

- **source**: File, Kinesis and Pub/Sub stream sources

### Documentation

- LakeLogic links go to the Core docs; schema links go to the published schema
- Serve on olc.lakelogic.io; links point at the new docs addresses
- Google Search Console verification file
- Links point at lakelogic.io
- Desktop text 18px (one point above the original 17px)
- Text 5% above default (was 10%)
- Text 10% larger, as at 110% zoom
- Update changelog for v0.28.0
## [0.28.0] — 2026-10-24

### Added

- **materialization**: Snapshot_reconcile deletion for sources that send complete snapshots

### Build

- Package summary, keywords, classifiers and project links for PyPI

### CI/CD

- Test every Python version the classifiers name (3.9-3.13)

### Documentation

- Light and dark README banners
- Update changelog for v0.27.0
## [0.27.0] — 2026-10-23

### Added

- **recipes**: Ship tested ingestion recipes with the reference and skill files

### Build

- **deps**: Refresh the lockfile to the latest patched versions
## [0.26.0] — 2026-10-20

### Added

- **models**: Validate compliance.retention, a contract's own retention period

### Documentation

- **llms**: Two common mistakes from the Claude exit test; eval runner can ask Claude via claude -p
- Update changelog for v0.25.0
## [0.25.0] — 2026-10-14

### Added

- **conformance**: Iceberg write cases on catalog tables, on Polars, DuckDB and Spark
- Llms.txt, published schema $id, YAML 1.2 booleans in the validator, LLM authoring evaluation

### Documentation

- Update changelog for v0.24.0
## [0.24.0] — 2026-10-14

### Added

- **conformance**: A run must stop before writing over data stored in another table format

### Build

- **release**: Use the sibling LakeLogic venv, not whatever python is first on PATH

### Documentation

- Update changelog for v0.23.0
## [0.23.0] — 2026-10-14

### Added

- **conformance**: 106 cases run on Polars, DuckDB and Spark, from 58

### Documentation

- Schema evolution value is allow, not all
- Update changelog for v0.22.0
## [0.22.0] — 2026-10-13

### Added

- Add domain catalog prefix and layer-specific schema roots to RegistryEnvironment and SystemStorage

### Documentation

- Update changelog for v0.21.1
- Add section on defaults from system config in materialization
## [0.21.1] — 2026-10-09

### Fixed

- Adjust import statements to comply with dependency checks
## [0.21.0] — 2026-10-08

### Added

- **source**: Typed source.options per format, kind and source type; unittest-style tests

### Changed

- Improve code formatting and organization across multiple files

### Documentation

- Update changelog for v0.20.1
## [0.20.0] — 2026-10-07

### Added

- Add quality phase checks and new case examples for execution order

### Documentation

- Update changelog for v0.19.0
## [0.19.0] — 2026-10-03

### Added

- **transformation**: Deduplicate never collapses blank keys; add blank_keys (quarantine|keep)

### Documentation

- Regenerate changelog after merging main
- Update changelog for v0.18.0
- Update changelog for v0.17.0
## [0.18.0] — 2026-10-01

### Added

- **skills**: Generate the OLC format reference into every agent skill on release
## [0.17.0] — 2026-10-01

### Added

- Add quality coverage expectations for silver and gold contracts

### Documentation

- Update changelog for v0.16.0
## [0.16.0] — 2026-09-28

### Added

- Enhance source type handling and documentation; add tests for bundled docs

### Documentation

- Update changelog for v0.15.0
- Update changelog for v0.14.0
## [0.15.0] — 2026-09-21

### Added

- Add support for SCD1 surrogate key in materialization and update documentation
## [0.14.0] — 2026-09-15

### Added

- Introduce data product and expected output references in contracts

### Documentation

- Reorganize changelog for clarity and update versioning
- Update changelog for v0.12.0
## [0.12.0] — 2026-09-10

### Added

- Support multiple source formats for conformance cases
- Add .gitattributes for CHANGELOG.md merge strategy and update changelog format

### Documentation

- Update changelog for v0.11.0
## [0.11.0] — 2026-09-04

### Documentation

- Update changelog for v0.10.0
## [0.10.0] — 2026-09-04

### Added

- **changelog**: Improve changelog generation and handle push failures
## [0.9.0] — 2026-09-04

### Added

- **registry**: Add ActiveGates model and integrate into RegistryDocument
## [0.8.0] — 2026-09-04

### Added

- **conformance**: Close every known gap, add rename coverage
- **models**: Validate _domain.yaml and _system.yaml against the standard
- **registry**: Add canonical and deprecated notification event mappings
- **tests**: Refactor test cases to use unittest and improve readability
- Bump version to 0.8.0 in pyproject.toml
- Read contract YAML the way the runtime does, and declare what it writes

### Documentation

- Update changelog for v0.7.0

### Fixed

- **conformance**: Retry toPandas, the call that actually flakes
## [0.7.0] — 2026-08-29

### Added

- **models**: Add the completeness service level
- Enhance SCD2 configuration with detailed key vocabulary and validation tests
## [0.6.0] — 2026-08-23

### Added

- Update deduplication transformation and add upstream sources support

### Build

- **release**: Exit cleanly when there is nothing to bump

### Documentation

- Update README and documentation for clarity and consistency
- Update changelog for v0.4.0

### Styling

- **conformance**: Silence E402 on imports deferred past _require guards
## [0.4.0] — 2026-08-19

### Added

- Add self-referential consumers field to DownstreamConsumer model

### CI/CD

- **docs**: Deploy mkdocs site to GitHub Pages on push to main

### Documentation

- **providers**: Mark private-repo providers as 'Coming soon'
- Update changelog for v0.3.1

### Fixed

- **release**: Annotate the re-attached tag so --follow-tags pushes it
## [0.3.1] — 2026-08-18

### Added

- **skills**: Expand agent integrations to 11 assistants
- **skills**: Agent integrations for 7 assistants (add Cursor/Copilot/Gemini/Windsurf/Cline)
- Add changelog generation workflow and update related configurations
- Add new conformance cases for dataset uniqueness, external logic extraction, regex extraction, and SCD2 dimension handling
- Implement strict OLC v1 model with nested key validation
- Real olc CLI + Claude/Codex agent integrations (skills/)

### Build

- Self-contained wheel + PyPI publish workflow

### CI/CD

- **publish**: Switch to PyPI Trusted Publishing (OIDC)
- Skip runtime-conformance until LAKELOGIC_REF is pinned

### Documentation

- **agent-workflow**: Validate against contract-generated synthetic data (no real data needed)
- **providers**: Define RideFlow on first mention
- **quality**: Expand dataset rules with quality-SLO use-case scenarios
- **quality**: Make Validation & Quality SQL-centric + fix shorthand keys
- **readme**: Update materialization location for clarity in sales domain
- **readme**: Enhance SQL rules section with business shorthands and multi-source support for clarity
- **readme**: Enhance contract details with additional fields and validation rules for completeness and correctness
- **readme**: Clickable engine/format links under the banner
- **readme**: Richer banner + link fixes + trim badges
- **readme**: Restyle in the spec-framework format (OpenSpec-aligned)
- **reference**: Link each field-reference row to its deep-dive page
- **theme**: Follow OS colour preference (prefers-color-scheme)
- **theme**: Default to the dark (near-black) scheme
- **theme**: Use LakeLogic logo + fix stray mermaid 'Syntax error' bomb
- **theme**: Force mermaid diagrams full-width (override inline max-width)
- **theme**: Render mermaid diagrams at full content width (bigger, more legible)
- **transformation**: Accurate copy-pasteable example for every op
- Engines compose on one platform + fix why-pydantic mermaid
- Sharpen positioning, add full-contract reference, rename runtime→framework
- Update README, banner, and index descriptions for clarity and consistency
- Drop the OpenSpec star count (~65k) — keep the reference, not the metric
- Adopt the LakeLogic doc-site design system
- External_logic — spectrum framing + concrete PySpark sample
- Add External Logic reference (Spark, notebooks, stored procs, dbt)
- How OLC works alongside greenfield & brownfield platforms
- Add plain-language 'AI Data Agents' on-ramp
- OLC portable across AI agents too — data-native verbs, persistent intent, open integration
- Actively embrace ODCS + add a runtime-free CI validator
- Sharpen OLC as an independent standard (spec vs runtime, scope, dialects, CI gate)
- Give Lineage its own page + add graph & Airflow-style DAG lineage
- Add Agent Workflow — spec-driven data products for AI agents
- Frame OLC as complementing ODCS + cite the spec-driven movement (OpenSpec)
- Add Execution Order page capturing pre & post
- Emphasize SQL-native — transformation ops show SQL variant first
- Comprehensive lifecycle authoring reference (every option) + library map
- Full mkdocs-material site + Terraform-style provider matrix
---

<!-- Link definitions -->
[0.40.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.39.0...v0.40.0
[0.39.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.38.1...v0.39.0
[0.38.1]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.38.0...v0.38.1
[0.38.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.37.1...v0.38.0
[0.37.1]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.37.0...v0.37.1
[0.37.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.36.2...v0.37.0
[0.36.2]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.36.1...v0.36.2
[0.36.1]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.36.0...v0.36.1
[0.36.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.35.1...v0.36.0
[0.35.1]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.35.0...v0.35.1
[0.35.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.34.0...v0.35.0
[0.34.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.33.1...v0.34.0
[0.33.1]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.33.0...v0.33.1
[0.33.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.32.0...v0.33.0
[0.32.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.31.2...v0.32.0
[0.31.2]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.31.1...v0.31.2
[0.31.1]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.31.0...v0.31.1
[0.31.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.30.0...v0.31.0
[0.30.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.29.1...v0.30.0
[0.29.1]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.29.0...v0.29.1
[0.29.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.28.0...v0.29.0
[0.28.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.27.0...v0.28.0
[0.27.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.26.0...v0.27.0
[0.26.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.25.0...v0.26.0
[0.25.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.24.0...v0.25.0
[0.24.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.23.0...v0.24.0
[0.23.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.22.0...v0.23.0
[0.22.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.21.1...v0.22.0
[0.21.1]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.21.0...v0.21.1
[0.21.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.20.0...v0.21.0
[0.20.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.19.0...v0.20.0
[0.19.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.18.0...v0.19.0
[0.18.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.17.0...v0.18.0
[0.17.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.16.0...v0.17.0
[0.16.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.15.0...v0.16.0
[0.15.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.14.0...v0.15.0
[0.14.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.12.0...v0.14.0
[0.12.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.10.0...v0.11.0
[0.10.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.4.0...v0.6.0
[0.4.0]: https://github.com/LakeLogic/open-lakehouse-contract/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/LakeLogic/open-lakehouse-contract/releases/tag/v0.3.1

