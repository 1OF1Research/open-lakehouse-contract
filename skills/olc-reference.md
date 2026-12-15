# Open Lakehouse Contract — format reference

Generated from `schema/open-lakehouse-contract.schema.json` (sha `30d8826f72b0`). Do not
edit by hand: run `python scripts/generate_reference.py`. When writing or changing a
contract, use ONLY the keys below, then validate with `olc validate <path>`.

## Where things go

These are the placements agents most often get wrong; the validator rejects the wrong ones.

```yaml
model:
  fields:
    - {name: order_id, type: integer}    # no `primary_key:` or `unique:` on a field
    - {name: line_no, type: integer}
primary_key: [order_id, line_no]         # TOP LEVEL, a list — never under `model`
quality:
  dataset_rules:                         # `unique` is a DATASET rule, never a row rule
    - unique: email                      # one column
    - unique: [order_id, line_no]        # composite key
    - unique: {field: email, severity: medium}      # mapping: exactly one of
    - {name: sku_unique, unique: sku}                #   field | columns; labels
                                                     #   (name, severity, category,
                                                     #   description) beside or inside
```

- `primary_key` makes a conforming runtime check the key is unique (LakeLogic adds a
  `<keys>_unique` dataset rule). Do not repeat it: a `unique` rule, or a
  `COUNT(DISTINCT …)` SQL rule, over the same columns is treated as that check.
- `unique` mapping keys are only `field`, `columns` (alias `fields`), `name`, `severity`,
  `category`, `description`. Anything else (`column:`, `key:`) is rejected.


## Common shapes

```yaml
quality:
  fail_pipeline_on_dataset_error: true
  row_rules:                       # checked per row; failing rows are quarantined
    - not_null: [trip_id, pickup_at]
    - accepted_values: {field: status, values: [completed, cancelled]}
    - name: fare_non_negative
      category: validity           # completeness | uniqueness | validity | consistency | accuracy
      description: Fares are never negative
      sql: "fare_amount >= 0"
      severity: high
  dataset_rules:                   # checked once per run, over the whole dataset
    - unique: trip_id
    - row_count_between: {min: 1}
    - name: dropoff_after_pickup
      category: consistency
      sql: "SELECT SUM(CASE WHEN dropoff_at < pickup_at THEN 1 ELSE 0 END) = 0 FROM source"
transformations:
  - phase: pre
    sql: "SELECT * FROM source WHERE trip_id IS NOT NULL"
  - phase: post
    derive: {field: duration_minutes, sql: "date_diff('minute', pickup_at, dropoff_at)"}
```

There is no `rules:`, `type:`, `assertion:`, `checks:` or `tests:` key anywhere in a
contract. Unknown keys are rejected.

## Writing to a database

A contract can write to a database as well as to cloud storage. When it does, write its
**quarantine** and **run log** to a database too. Never leave rejects or logs unwritten because
the target is not cloud storage.

**`format: database`** - the runtime's native writer: a bulk load and one upsert statement per
batch, in one transaction. Postgres, MySQL / MariaDB, SQL Server / Azure SQL, DuckDB, SQLite.
The fast choice for frequent loads (a 1,200-row merge in ~0.02 s on Postgres, unchanged rows
not rewritten).

```yaml
# a contract
primary_key: [symbol, ts]              # needed for merge and on_conflict: ignore
materialization:
  format: database
  connection: env:PG_URL               # postgresql:// | mysql:// | mssql:// | duckdb:/// | sqlite:///
  table: market_data.market_bars       # schema.table, created when missing
  strategy: merge                      # append | merge | overwrite   (scd2: use format: dlt)
  write: {only_changed: true}          # optional: on_conflict, only_changed, batch_size,
                                       #   create_table, allow_empty_overwrite
quarantine:
  format: database
  connection: env:PG_URL
  table: quarantine.quarantine_market_bars
```

```yaml
# _system.yaml (or the contract's metadata) - the run log
metadata:
  run_log_backend: database
  run_log_table: lakelogic.run_logs
  run_log_connection: env:PG_URL       # defaults to materialization.connection
```

**`format: dlt`** - any destination dlt supports (and API sources). Slower per write.

```yaml
materialization:
  format: dlt
  dlt_destination: postgres            # postgres | mssql | snowflake | bigquery | duckdb | …
  dlt_credentials: env:PG_URL
  dlt_dataset_name: silver
quarantine:
  format: dlt
  table: quarantine_orders
  dlt_destination: postgres
  dlt_credentials: env:PG_URL
```

- `connection` / `dlt_credentials` are references (`env:NAME`, `${ENV:NAME}`, `keyvault://…`),
  never values.
- A failed dataset rule can set the batch aside (`quality.on_dataset_failure: quarantine`), or only
  the failing groups (`quarantine_scope: [symbol]`); the rest of the batch is still written.


## Business map

Business names live in the domain file; contracts refer to them by name. Do not copy a
definition into a contract.

```yaml
# _domain.yaml — domain-only (never _system.yaml)
concepts:
  Trip:                                  # the business name contracts refer to
    definition: One ride from pickup to drop-off.
    identifier: trip_id                  # one column
    also_called: [ride, fct_trip]        # keep the old technical name when renaming
relationships:
  - {from: Rider, verb: books, to: Trip, cardinality: one_to_many}   # or unknown — never guess
```

```yaml
# a contract
entity: Trip                             # TOP LEVEL — never under `info`
model:
  fields:
    - {name: rider_id, type: string, identifies: Rider}
    - {name: payer_id, type: string, identifies: Customer, role: payer}
```

- Concepts, links and names you infer are **suggestions**. Propose them as a change to
  `_domain.yaml` for a person to merge; never write them as agreed.
- When editing `_domain.yaml`, change only `concepts:` / `relationships:` / `story:` and
  leave comments, headers and the rest of the file untouched.
- A date dimension (`date_key`) is not a business relationship; do not link concepts
  through it.


## Top level

| key | type | notes |
|---|---|---|
| `version` | string | **required** |
| `info` | Info | **required** |
| `model` | Model | **required** |
| `extensions` | object (free-form) |  |
| `metadata` | object (free-form) |  |
| `server` | StrictServer (nullable) |  |
| `source` | SourceConfig (nullable) |  |
| `environments` | map[string → Environment] |  |
| `links` | list[Link] |  |
| `dataset` | string (nullable) |  |
| `primary_key` | list[string] | Column(s) that identify a row. Drives merge/SCD2. A conforming runtime checks the key is unique and not null: a row with a null key column is quarantined, never written. |
| `natural_key` | list[string] | DEPRECATED. Still accepted so existing contracts validate; a conforming runtime does not read it. `primary_key` is the business key (SCD2 matches versions on it, and a type-1 surrogate key is a hash of it). State version uniqueness as a `unique` rule, e.g. `unique: {columns: [customer_id, effective_from]}`. |
| `lineage` | LineageConfig (nullable) |  |
| `materialization` | Materialization (nullable) |  |
| `logic` | string (nullable) |  |
| `external_logic` | ExternalLogic (nullable) |  |
| `match` | MatchConfig (nullable) | Find the records, across tables, that are the same person, supplier or thing. Produces one row per record with its permanent id. |
| `golden_record` | GoldenRecordConfig (nullable) | One row per permanent id, each value from the most trusted system that has it. Reads the output of a `match` contract. |
| `observatory` | object (free-form) (nullable) |  |
| `extraction` | ExtractionConfig (nullable) |  |
| `upstream` | list[string] |  |
| `upstream_contracts` | list[UpstreamContractRef] |  |
| `upstream_sources` | list[UpstreamSource] |  |
| `downstream` | list[DownstreamConsumer] |  |
| `schedule` | string (nullable) |  |
| `schema_policy` | SchemaPolicy (nullable) |  |
| `quality` | Quality (nullable) |  |
| `transformations` | list[Transformation] |  |
| `service_levels` | ServiceLevel (nullable) |  |
| `profiling` | Profiling (nullable) |  |
| `quarantine` | Quarantine (nullable) |  |
| `compliance` | object (free-form) | Compliance settings. Open map; `retention` is modelled (ContractRetention): this contract's own retention period, overriding its domain's layer period. `erasure` is modelled (ContractErasure): `subject_id_column` names the field that identifies the data subject. |
| `tier` | string (nullable) |  |
| `entity` | string (nullable) | Business map: the business concept this contract represents (e.g. `Payment`), by its name in the domain file's `concepts`. Optional; merging it confirms the mapping. |
| `contract_file_name` | string (nullable) |  |
| `metrics` | list[Metric] | Declared metrics: what this gold table's numbers mean, e.g. `Revenue = SUM(gross_revenue_amount)`. Expressions name only this contract's columns and metrics. |

Unknown keys rejected.

## Info

Contract metadata such as title, version, and ownership.

| key | type | notes |
|---|---|---|
| `title` | string | **required** |
| `table_name` | string (nullable) |  |
| `version` | string | default `"1.0.0"` |
| `description` | string (nullable) |  |
| `owner` | string (nullable) |  |
| `contact` | string \| map[string → string] (nullable) |  |
| `target_layer` | string (nullable) |  |
| `status` | string (nullable) |  |
| `classification` | string (nullable) |  |
| `domain` | string (nullable) |  |
| `system` | string (nullable) |  |
| `data_product` | string (nullable) |  |
| `data_product_output` | string (nullable) |  |

Unknown keys rejected.

## Model

Schema model definition.

| key | type | notes |
|---|---|---|
| `fields` | list[FieldDefinition] |  |
| `grain` | string (nullable) |  |
| `grain_key` | list[string] |  |

Unknown keys rejected.

## StrictServer

The `server` block, strict — corrected `mode` enum, no unknown keys.

| key | type | notes |
|---|---|---|
| `type` | string (nullable) |  |
| `path` | string | **required** |
| `format` | string | default `"parquet"` |
| `mode` | "validate" \| "ingest" | default `"validate"` |
| `cast_to_string` | boolean | default `false` |
| `schema_policy` | SchemaPolicy (nullable) |  |
| `post_ingestion` | PostIngestionConfig (nullable) |  |

Unknown keys rejected.

## SourceConfig

Source acquisition settings.

| key | type | notes |
|---|---|---|
| `type` | "landing" \| "stream" \| "table" \| "delta" \| "iceberg" \| "database" \| "dlt" \| "sftp" | **required** · The kind of source. One of: `landing`: Files in a landing directory or object store (CSV, JSON, JSONL, Parquet), selected by `path` + `pattern`, parsed per `format`.; `stream`: A file or table location read in micro-batches, advanced by `watermark_field`.; `table`: An upstream lakehouse table: a catalog name or a `table:` reference in `path`.; `delta`: A Delta table directory, read by `path` without a catalog.; `iceberg`: An Iceberg table directory, read by `path` without a catalog.; `database`: A relational database, read by `query` over a connection in `options`.; `dlt`: An HTTP API or a dlt verified source, declared in the `dlt` block.; `sftp`: Files on an SFTP server: `path` is sftp://user@host[:port]/dir; auth in `options`. |
| `query` | string (nullable) |  |
| `path` | string (nullable) |  |
| `format` | "csv" \| "tsv" \| "json" \| "ndjson" \| "jsonl" \| "xml" \| "xlsx" \| "xls" \| "excel" \| "fixed_width" \| "avro" \| "parquet" \| "delta" \| "iceberg" \| "pdf" \| "docx" \| "pptx" \| "html" \| "image" (nullable) | How the files are parsed. One of: `csv`: Delimited text (comma by default; see `delimiter`). `.csv` / `.tsv` files.; `tsv`: Tab-separated text: `csv` with a tab delimiter.; `json`: JSON: one document per file, or one per line (see `multiline`).; `ndjson`: Newline-delimited JSON: one document per line (`.ndjson`).; `jsonl`: Same as `ndjson` (`.jsonl`).; `xml`: XML: one row per record element (see `row_tag`).; `xlsx`: Excel workbook (`.xlsx`).; `xls`: Legacy Excel workbook (`.xls`).; `excel`: Excel workbook, `.xlsx` or `.xls`.; `fixed_width`: Fixed-width text: each field at a fixed position (see `columns` or field `range`).; `avro`: Avro container files (`.avro`).; `parquet`: Parquet files.; `delta`: A Delta table.; `iceberg`: An Iceberg table.; `pdf`: PDF documents, for `extraction`.; `docx`: Word documents, for `extraction`.; `pptx`: PowerPoint documents, for `extraction`.; `html`: HTML pages, for `extraction`.; `image`: Images, for `extraction`. |
| `options` | CsvOptions \| ExcelOptions \| JsonOptions \| XmlOptions \| FixedWidthOptions \| AvroOptions \| ParquetOptions \| TableOptions \| DocumentOptions \| DatabaseOptions \| MongoDbOptions \| SftpOptions \| KafkaOptions \| EventHubsOptions \| DeltaStreamOptions \| IcebergStreamOptions \| FileStreamOptions \| KinesisStreamOptions \| PubSubStreamOptions (nullable) | Settings for reading this source. Which keys are allowed depends on the source: `type: stream` + `kind` (KafkaOptions / EventHubsOptions), `type: database` (DatabaseOptions, or MongoDbOptions for a mongodb:// path), `type: sftp` (SftpOptions plus the format's options), otherwise `format` (CsvOptions, ExcelOptions, JsonOptions, XmlOptions, FixedWidthOptions, AvroOptions, ParquetOptions, TableOptions, DocumentOptions). Unknown keys are rejected; a credential must be `env:VAR`. |
| `load_mode` | string | default `"full"` |
| `pattern` | string (nullable) |  |
| `watermark_field` | string (nullable) |  |
| `cdc_op_field` | string (nullable) |  |
| `cdc_delete_values` | list[string] |  |
| `cdc_timestamp_field` | string (nullable) |  |
| `dlt` | DltSourceConfig (nullable) |  |
| `partition` | SourcePartition (nullable) |  |
| `empty_behavior` | "skip" \| "fail" (nullable) |  |
| `watermark_strategy` | string (nullable) | default `"max_target"` |
| `target_path` | string (nullable) |  |
| `lookback` | string (nullable) |  |
| `from_date` | string (nullable) |  |
| `to_date` | string (nullable) |  |
| `pipeline_log_table` | string (nullable) |  |
| `pipeline_name` | string (nullable) |  |
| `manifest_path` | string (nullable) |  |
| `watermark_date_parts` | list[string] \| map[string → string] (nullable) |  |
| `partition_filters` | object (free-form) |  |
| `flatten_nested` | boolean \| list[string] | default `false` |
| `post_ingestion` | PostIngestionConfig (nullable) |  |

Unknown keys rejected.

## Environment

Environment-specific path/format overrides.

| key | type | notes |
|---|---|---|
| `path` | string | **required** |
| `format` | string (nullable) |  |

Unknown keys rejected.

## Link

Reference dataset link (file path or table name).

| key | type | notes |
|---|---|---|
| `name` | string | **required** |
| `path` | string (nullable) |  |
| `type` | string | default `"parquet"` |
| `table` | string (nullable) |  |
| `broadcast` | boolean | default `false` |
| `columns` | list[string] |  |
| `filter` | string (nullable) |  |
| `query` | string (nullable) |  |

Unknown keys rejected.

## LineageConfig

Lineage capture settings.

| key | type | notes |
|---|---|---|
| `enabled` | boolean | default `false` |
| `capture_source_path` | boolean | default `true` |
| `capture_timestamp` | boolean | default `true` |
| `capture_run_id` | boolean | default `true` |
| `source_column_name` | string | default `"_lakelogic_source"` |
| `timestamp_column_name` | string | default `"_lakelogic_processed_at"` |
| `run_id_column_name` | string | default `"_lakelogic_run_id"` |
| `capture_contract_name` | boolean | default `true` |
| `contract_name_column_name` | string | default `"_lakelogic_contract_name"` |
| `capture_domain` | boolean | default `true` |
| `capture_system` | boolean | default `true` |
| `domain_column_name` | string | default `"_lakelogic_domain"` |
| `system_column_name` | string | default `"_lakelogic_system"` |
| `capture_created_at` | boolean | default `true` |
| `created_at_column_name` | string | default `"_lakelogic_created_at"` |
| `capture_created_by` | boolean | default `true` |
| `created_by_column_name` | string | default `"_lakelogic_created_by"` |
| `created_by_override` | string (nullable) |  |
| `preserve_upstream` | list[string] |  |
| `upstream_prefix` | string | default `"_upstream"` |
| `run_id_source` | string | default `"run_id"` |

Unknown keys rejected.

## Materialization

Materialization settings for writing outputs.

| key | type | notes |
|---|---|---|
| `strategy` | string | default `"append"` |
| `partition_by` | list[string] |  |
| `cluster_by` | list[string] |  |
| `reprocess_policy` | string | default `"overwrite_partition"` |
| `reprocess_date_column` | string (nullable) |  |
| `target_path` | string (nullable) |  |
| `format` | string (nullable) |  |
| `location` | string (nullable) |  |
| `scd2` | object (free-form) (nullable) | Slowly-changing-dimension (type 2) settings, used when `strategy: scd2`. All keys are optional; each has a runtime default. Known keys: surrogate_key, surrogate_key_strategy, effective_from_field, effective_to_field, current_flag_field, version_column, change_reason_column, track_columns, timestamp_field / change_date_field (aliases), end_date_default / effective_to_default (aliases), start_date_default / effective_from_default (aliases), default_effective_from, merge_dedup_guard, and unknown_member (nested: enabled, surrogate_key_value, default_values). The strict OLC v1 path rejects any other key: omitting `track_columns` means 'treat every incoming row as a change', so a misspelling of it silently produces unbounded version history. |
| `scd1` | object (free-form) (nullable) | Type-1 dimension surrogate key, used with `strategy: merge`. The table keeps one row per `primary_key`, overwritten in place; this block adds the key facts point at. Known keys: surrogate_key (the column written, placed first), surrogate_key_strategy (`hash` — sha256 of the primary-key values joined with '\|', first 16 hex chars, stable across runs — or `uuid`, new every run; default `hash`), and unknown_member (nested: enabled, surrogate_key_value, default_values; falls back to `materialization.unknown_member`). The key is a hash of `primary_key`. The strict OLC v1 path rejects any other key. |
| `fact` | FactConfig (nullable) |  |
| `soft_delete_column` | string (nullable) | With `strategy: merge`: the column set to `soft_delete_value` when a record is deleted - by a source delete signal (`source.cdc_op_field` / `cdc_delete_values`) or by `deletion: {strategy: snapshot_reconcile}`. Omit it and deleted records are REMOVED (hard delete). |
| `soft_delete_value` | any | default `true` |
| `soft_delete_time_column` | string (nullable) | Column stamped with when the record was deleted. |
| `soft_delete_reason_column` | string (nullable) | Column recording why: `cdc_delete_signal` or `missing_from_snapshot`. |
| `deletion` | DeletionConfig (nullable) | How deletes are DETECTED when the source never says so. Use `{strategy: snapshot_reconcile}` when every load is a FULL file of the current records (a daily full extract, e.g. over SFTP): a key in the table but missing from the load is deleted. Needs `strategy: merge` and `primary_key`. Never use it on an incremental feed - every record not in that batch would be deleted. |
| `table_properties` | map[string → string] (nullable) |  |
| `compaction` | object (free-form) (nullable) |  |
| `unknown_member` | object (free-form) (nullable) |  |
| `merge_dedup_guard` | boolean (nullable) | default `false` |
| `secondary_targets` | list[SecondaryTarget] (nullable) |  |
| `dlt_destination` | string (nullable) |  |
| `dlt_credentials` | any (nullable) |  |
| `dlt_dataset_name` | string (nullable) |  |
| `connection` | string (nullable) | With `format: database`: a secret reference to the connection URL (`env:PG_URL`). |
| `table` | string (nullable) | With `format: database`: the target `schema.table`. |
| `write` | DatabaseWrite (nullable) |  |

Unknown keys rejected.

## ExternalLogic

External logic hook for advanced processing.

| key | type | notes |
|---|---|---|
| `type` | string | **required** |
| `path` | string | **required** |
| `engine` | string | **required** |
| `entrypoint` | string | default `"run"` |
| `args` | object (free-form) |  |
| `output_path` | string (nullable) |  |
| `output_format` | string (nullable) |  |
| `handles_output` | boolean (nullable) |  |
| `kernel_name` | string (nullable) |  |

Unknown keys rejected.

## MatchConfig

Which records are the same person or thing.

| key | type | notes |
|---|---|---|
| `name` | string | **required** · What is matched, such as `person`. |
| `method` | "exact" \| "rules" \| "splink" | **required** · `exact`: both sides share a reliable id. `rules`: points you set. `splink`: weights learned from the data. |
| `source_name` | string | **required** · The name this contract's own source is recorded under, such as `silver_resident`. Permanent: changing it makes every record of that table new. |
| `key` | string | **required** · The column that identifies a record in this contract's source. |
| `with` | list[string \| MatchTable] | The other tables, by their name in `links`. Leave out to find repeats inside one table. |
| `on` | list[string] | `exact` only. The shared id column(s). |
| `compare` | list[MatchField] |  |
| `only_compare_when_same` | list[string \| list[string]] | Two records are compared when ANY entry agrees. An entry that is a list needs all of its fields to agree. |
| `never_accept_when` | list[MatchGuard] | Pairs that go to a person however high they score. Required when a `person_name` is compared, because relatives share a surname and an address. |
| `accept_at` | number (nullable) | Join automatically at this score. `rules`: 0 to 100. `splink`: 0 to 1. |
| `review_at` | number (nullable) | Ask a person from this score. |
| `model` | string (nullable) | `splink` only. The approved, saved weights. |
| `id_column` | string (nullable) | The permanent id column. Default `<name>_id`. |

Unknown keys rejected.

## GoldenRecordConfig

One row per permanent id, read from a ``match`` contract's output.

| key | type | notes |
|---|---|---|
| `key` | string | **required** · The permanent id column, such as `person_id`. |
| `sources` | list[string] | **required** · The systems in the order they are trusted, by the names the match recorded. Each field takes the first one that has a value. |
| `prefer` | map[string → list[string]] | A different order for one field. Systems left out follow in the usual order. |

Unknown keys rejected.

## ExtractionConfig

LLM extraction configuration for unstructured data processing.

| key | type | notes |
|---|---|---|
| `provider` | string | **required** · Who extracts. `document`: offline, no LLM - reads each PDF, scan, image or Word file (source.format pdf \| image \| docx) into one row, each field filled by its regex (see `patterns` / field `extraction_examples`); needs LakeLogic Core 1.82+ with `lakelogic[documents]`. `regex`: the same over a text column. Otherwise an LLM provider (`openai`, `anthropic`, ...) for values that are not labelled or must be inferred. |
| `model` | string | default `"auto"` |
| `temperature` | number | default `0.1` |
| `max_tokens` | integer | default `1000` |
| `response_format` | string | default `"json"` |
| `prompt_template` | string (nullable) |  |
| `system_prompt` | string (nullable) |  |
| `text_column` | string (nullable) |  |
| `context_columns` | list[string] |  |
| `line_items` | LineItemsConfig (nullable) | One row per item instead of one per document. Needs a model provider: the pattern readers find one value per field. A document with no items keeps one row with its item fields empty. |
| `send` | "auto" \| "text" \| "picture" | default `"text"` · What a model provider is given. `text`: the document's text (OCR for a scan). `auto`: the picture of a scan or photo when the provider's models read pictures, the text of anything else. `picture`: always the picture. |
| `date_order` | "day_first" \| "month_first" (nullable) | Which way round the documents print a date such as 02/11/2026. Without it such a date is left as printed and fails a `date` field's type; a month written as a word, and a day above 12, need no order. |
| `escalate` | EscalateConfig (nullable) | With `provider: document`: the model that reads only the documents LakeLogic's own reader read badly. |
| `preprocessing` | PreprocessingConfig (nullable) |  |
| `output_schema` | list[FieldDefinition] |  |
| `patterns` | map[string → string] (nullable) | field -> regex with ONE capture group, for `provider: document` / `regex`. Wins over a field's `extraction_examples`. |
| `batch_size` | integer | default `50` |
| `concurrency` | integer | default `5` |
| `retry` | RetryConfig (nullable) |  |
| `confidence` | ConfidenceConfig (nullable) |  |
| `max_cost_per_run` | number (nullable) |  |
| `max_rows_per_run` | integer (nullable) |  |
| `fallback_model` | string (nullable) |  |
| `fallback_provider` | string (nullable) |  |
| `redact_pii_before_llm` | boolean | default `false` |
| `pii_fields` | list[string] |  |

Unknown keys rejected.

## UpstreamContractRef

A structured reference to an upstream contract this one depends on.

| key | type | notes |
|---|---|---|
| `contract` | string | **required** |
| `layer` | string (nullable) |  |
| `domain` | string (nullable) |  |
| `system` | string (nullable) |  |
| `note` | string (nullable) |  |

Unknown keys rejected.

## UpstreamSource

An upstream *origin* of a contract's data that is **not** itself an OLC contract — a source system, a landing zone, an external file / API / database / stream, etc.

| key | type | notes |
|---|---|---|
| `type` | string | **required** |
| `name` | string | **required** |
| `system` | string (nullable) |  |
| `path` | string (nullable) |  |
| `format` | string (nullable) |  |
| `catalog_path` | string (nullable) |  |
| `owner` | string (nullable) |  |
| `description` | string (nullable) |  |
| `note` | string (nullable) |  |
| `columns_used` | list[string] |  |
| `upstream_sources` | list[UpstreamSource] |  |

Unknown keys rejected.

## DownstreamConsumer

A downstream consumer of a contract's output.

| key | type | notes |
|---|---|---|
| `type` | string | **required** |
| `name` | string | **required** |
| `platform` | string (nullable) |  |
| `url` | string (nullable) |  |
| `owner` | string (nullable) |  |
| `description` | string (nullable) |  |
| `refresh` | string (nullable) |  |
| `destination` | string (nullable) |  |
| `format` | string (nullable) |  |
| `delivery` | string (nullable) |  |
| `path` | string (nullable) |  |
| `columns_used` | list[string] |  |
| `sla` | string (nullable) |  |
| `managed` | boolean (nullable) |  |
| `consumers` | list[DownstreamConsumer] |  |

Unknown keys rejected.

## SchemaPolicy

Schema enforcement rules for unknown and evolving fields.

| key | type | notes |
|---|---|---|
| `evolution` | "strict" \| "append" \| "merge" \| "overwrite" \| "compatible" \| "allow" | default `"allow"` |
| `unknown_fields` | "quarantine" \| "drop" \| "allow" | default `"allow"` |

Unknown keys rejected.

## Quality

Quality rule groups for row and dataset checks.

| key | type | notes |
|---|---|---|
| `enforce_required` | boolean | default `true` |
| `fail_pipeline_on_dataset_error` | boolean | default `false` |
| `quarantine_scope` | list[string] | With `on_dataset_failure: quarantine`: set aside only the groups (by these columns, e.g. `[symbol]`) that fail a dataset rule; the rest of the batch is written. A NULL or NaN scope value is a group of its own. |
| `on_dataset_failure` | "continue" \| "stop" \| "quarantine" (nullable) | What a failed dataset rule does to the batch: `continue` (write it, report the failure; default), `stop` (write nothing, fail the run; same as `fail_pipeline_on_dataset_error: true`), or `quarantine` (send every row of the batch to quarantine with the rule as the reason, write nothing to the target, and carry on). Row rules are not affected. |
| `row_rules` | list[QualityRule \| RowRuleNotNull \| RowRuleAcceptedValues \| RowRuleRegexMatch \| RowRuleRange \| RowRuleReferentialIntegrity \| RowRuleLifecycleWindow] |  |
| `dataset_rules` | list[QualityRule \| DatasetRuleUnique \| DatasetRuleNullRatio \| DatasetRuleRowCountBetween] |  |

Unknown keys rejected.

## Transformation

Transformation step (SQL or structured).

| key | type | notes |
|---|---|---|
| `rename` | TransformationRename (nullable) |  |
| `derive` | TransformationDerive (nullable) |  |
| `lookup` | TransformationLookup (nullable) |  |
| `filter` | TransformationFilter (nullable) |  |
| `deduplicate` | TransformationDeduplicate (nullable) |  |
| `deduplicate_by_latest` | TransformationDeduplicateByLatest (nullable) |  |
| `select` | TransformationSelect (nullable) |  |
| `drop` | TransformationDrop (nullable) |  |
| `cast` | TransformationCast (nullable) |  |
| `trim` | TransformationTrim (nullable) |  |
| `lower` | TransformationLower (nullable) |  |
| `upper` | TransformationUpper (nullable) |  |
| `coalesce` | TransformationCoalesce (nullable) |  |
| `split` | TransformationSplit (nullable) |  |
| `explode` | TransformationExplode (nullable) |  |
| `map_values` | TransformationMapValues (nullable) |  |
| `rollup` | TransformationRollup (nullable) |  |
| `join` | TransformationJoin (nullable) |  |
| `pivot` | TransformationPivot (nullable) |  |
| `unpivot` | TransformationUnpivot (nullable) |  |
| `json_extract` | TransformationJsonExtract (nullable) |  |
| `date_range_explode` | TransformationDateRangeExplode (nullable) |  |
| `bucket` | TransformationBucket (nullable) |  |
| `date_diff` | TransformationDateDiff (nullable) |  |
| `sql` | string (nullable) |  |
| `phase` | string | default `"post"` |

Unknown keys rejected.

## ServiceLevel

Service-level settings for freshness, availability, row counts, and partition completeness.

| key | type | notes |
|---|---|---|
| `freshness` | string \| ServiceLevelObjective (nullable) |  |
| `availability` | number \| ServiceLevelObjective (nullable) |  |
| `row_count` | RowCountSLO (nullable) |  |
| `completeness` | number \| ServiceLevelObjective (nullable) | Partition completeness: the fraction (0.0-1.0) of EXPECTED partitions that must arrive for a partitioned source. Unlike `availability`, which is row-level, this is about whether an interval arrived at all -- the hole in the middle of a series that a check looking only at the newest record cannot see. DENOMINATOR: 'expected' means the intervals a seasonal baseline says ALWAYS deliver -- NOT every interval enumerated in the declared window. A source with genuinely idle intervals (a rideshare feed at 03:00) can therefore declare 1.0 and mean it. Were the denominator raw enumeration, every such contract would be forced to write 0.9 purely to stay quiet, and the number would stop meaning anything. GRAIN comes from `source.partition.format` (an `%H` token means hourly); there is no separate grain field. This is a COMMITMENT, not monitor tuning. Lookback, minimum history, tolerance for flaky intervals and alert routing are stateful and temporal, so they deliberately live in monitor configuration rather than in the contract, where a schedule change would silently make them wrong. |

Unknown keys rejected.

## Profiling

How a runtime profiles this contract's data (``lakelogic profile --contract``).

| key | type | notes |
|---|---|---|
| `enabled` | boolean | default `true` |
| `mode` | "full" \| "sample" | default `"full"` |
| `sample_rows` | integer (nullable) |  |
| `sample_percent` | number (nullable) |  |
| `sample_order` | "newest" \| "random" | default `"newest"` |
| `findings` | boolean | default `true` |

Unknown keys rejected.

## Quarantine

Quarantine settings and notification routing.

| key | type | notes |
|---|---|---|
| `target` | string (nullable) |  |
| `table` | string (nullable) |  |
| `location` | string (nullable) |  |
| `enabled` | boolean | default `true` |
| `include_error_reason` | boolean | default `true` |
| `strict_notifications` | boolean | default `true` |
| `fail_on_quarantine` | boolean | default `false` |
| `documents` | DocumentQuarantine (nullable) | Only for a contract that reads documents (`extraction`): how many rejected documents fail the run. Default: more than half, over at least 10 documents. |
| `notifications_enabled` | boolean | default `true` |
| `format` | string (nullable) |  |
| `write_mode` | string | default `"append"` |
| `notifications` | list[Notification] |  |
| `dlt_destination` | string (nullable) | With `format: dlt`, the database rejects are written to: postgres, mssql, snowflake, duckdb, … |
| `dlt_credentials` | any (nullable) | A secret reference for that database (`env:NAME`, `keyvault://…`), never a literal password. |
| `dlt_dataset_name` | string (nullable) | The schema the quarantine table is written in. Default: `quarantine`. |
| `dlt_pipeline_name` | string (nullable) | The dlt pipeline name. Default: `lakelogic_<table>_quarantine`. |
| `connection` | string (nullable) | With `format: database`: a secret reference to the connection URL. Rows are appended. |
| `write` | DatabaseWrite (nullable) |  |

Unknown keys rejected.

## ContractRetention

``compliance.retention`` on a contract.

| key | type | notes |
|---|---|---|
| `period` | string | **required** · How long a record may be kept: ISO 8601 (P90D, P6Y, P1Y6M) or the short form (400d, 6y). Overrides the domain's retention for this contract's layer. |
| `column` | string (nullable) | The column whose OLDEST value measures a record's age (e.g. signup_date). Omitted: the runtime's default age columns. |
| `starts` | "record_created" \| "relationship_ended" \| "custom" (nullable) | When the retention clock starts: record_created, relationship_ended (e.g. six years after an account closes), or custom (explain in `basis`). |
| `basis` | string (nullable) | Why this period applies (e.g. legal, contract, 'Tax: 6 years from signup'). |

Unknown keys rejected.

## ContractErasure

``compliance.erasure`` on a contract: the same keys as the domain's (``registry_v1.ComplianceErasure``), for this dataset only.

| key | type | notes |
|---|---|---|
| `strategy` | string (nullable) | How a subject's records are removed: delete, nullify, anonymize … |
| `subject_id_column` | string \| list[string] (nullable) | The field that identifies the data subject (e.g. resident_id): the key an access or erasure request is answered by. A list when a row identifies several people (e.g. [rider_id, driver_id]). Each must be a field of this contract. Overrides the domain's subject_id_column. |
| `emit_with_pipeline_metadata` | boolean (nullable) | Write erasure results with the pipeline's run metadata. |

Unknown keys rejected.

## Metric

One declared metric.

| key | type | notes |
|---|---|---|
| `name` | string | **required** · The business name, e.g. `Revenue`. |
| `of` | string (nullable) | The business concept it measures, by its ontology name. |
| `type` | "simple" \| "ratio" | default `"simple"` · `simple` (an aggregation) or `ratio` (numerator / denominator). |
| `aggregation` | "sum" \| "count" \| "count_distinct" \| "avg" \| "min" \| "max" (nullable) | sum \| count \| count_distinct \| avg \| min \| max (simple metrics with parts). |
| `expr` | string (nullable) | What is aggregated: a column, or a row-level expression (`price * quantity`). Never an aggregate. |
| `filter` | string (nullable) | Business state the metric counts (`status = 'completed'`). |
| `numerator` | string (nullable) | Ratio: the metric on top, by name. |
| `denominator` | string (nullable) | Ratio: the metric below, by name. Zero gives no data. |
| `expression` | string (nullable) | Fallback when the parts cannot say it: an aggregate over this contract's columns (`SUM(gross_revenue_amount)`), or arithmetic over other metrics (`Revenue / Trips`). Never beside parts. |
| `unit` | string (nullable) |  |
| `format` | string (nullable) | Display format for exports, e.g. `#,##0.00` or `0.0%`. |
| `additivity` | "additive" \| "semi_additive" \| "non_additive" (nullable) | `additive`; `semi_additive` (not summed over time, e.g. a balance); `non_additive` (a ratio or distinct count). Default: derived from the parts, else additive. |
| `description` | string (nullable) |  |
| `also_called` | list[string] | Other names the business has agreed mean this metric. |
| `dimensions` | list[string] | Columns it may be broken down by. Empty: LakeLogic chooses. |
| `date_column` | string (nullable) | The column its period is read from. |

Unknown keys rejected.

## FieldDefinition

Schema field definition.

| key | type | notes |
|---|---|---|
| `name` | string | **required** |
| `type` | string | **required** |
| `required` | boolean | default `false` |
| `pii` | boolean | default `false` |
| `phi` | boolean | default `false` |
| `sensitive` | boolean | default `false` |
| `classification` | string (nullable) |  |
| `description` | string (nullable) |  |
| `rules` | list[QualityRule] |  |
| `accepted_values` | list[any] (nullable) |  |
| `value_names` | map[string → list[string]] (nullable) | Other words people use for each allowed value, e.g. `{failed: [rejected, not accepted]}`, so a question saying 'rejected' filters on `failed`. Keys are values of this column (its `accepted_values` when declared). Meaning only: it never changes what the quality check accepts. |
| `min` | number (nullable) |  |
| `max` | number (nullable) |  |
| `foreign_key` | ForeignKeyRef (nullable) |  |
| `identifies` | string (nullable) | Business map: the concept this column identifies (e.g. `Customer`), by its name in the domain file's `concepts`. Optional; merging it confirms the mapping. |
| `role` | string (nullable) | Business map: the role the identified concept plays here, when one concept plays several (e.g. `payer`, `driver`). Optional. |
| `nullable` | boolean (nullable) |  |
| `milestone` | boolean | default `false` |
| `generated` | boolean | default `false` |
| `security_groups` | list[string] |  |
| `masking` | string (nullable) |  |
| `masking_format` | string (nullable) |  |
| `pii_vault` | string (nullable) |  |
| `extraction_task` | string (nullable) | What extraction fills this field from. `metadata`: a labelled value read with a regex (the first `extraction_examples` entry) under `provider: document` or `regex`. |
| `extraction_examples` | list[string] | Examples for extraction. Under `provider: document` the FIRST entry is the field's regex: the printed label then ONE capture group, e.g. `Invoice\s*No\s*[:\t ]*\s*([A-Z]{3}-\d{4})`. An amount typed `decimal` and a date typed `date` are read as a document prints them (`1,250.00`, `2 November 2026`); for 02/11/2026 see `extraction.date_order`. |
| `max_length` | integer (nullable) |  |
| `range` | list[integer] (nullable) |  |

Unknown keys rejected.

## PostIngestionConfig

Landing zone lifecycle policy — what to do with source files after successful Bronze ingestion.

| key | type | notes |
|---|---|---|
| `action` | "delete" \| "archive" \| "retain" | default `"retain"` |
| `cleanup_is_blocking` | boolean | default `false` |
| `archive_path` | string (nullable) |  |
| `on_error` | "retain" \| "move" | default `"retain"` |

Unknown keys rejected.

## CsvOptions

Options for `format: csv` / `tsv`.

| key | type | notes |
|---|---|---|
| `archive_member` | string (nullable) | Which members of a `.zip` to read, as a glob, e.g. `orders_*.csv`. Default: every member with the format's extension (a README is not data). `.gz` files need no option. |
| `implied_decimals` | map[string → integer] (nullable) | Digits after an implied decimal point, per field, e.g. `{amount: 2}` reads `12345` as 123.45 (mainframe and BACS layouts). |
| `date_formats` | map[string → string] (nullable) | Date / timestamp pattern per field, Spark/Java style, e.g. `{signup_date: yyyyMMdd, paid_at: "dd/MM/yyyy HH:mm:ss"}`. Default: ISO 8601 (`2026-10-01`, `2026-10-01 09:00:00`, `2026-10-01T09:00:00Z`). |
| `decimal_comma` | boolean (nullable) | Numbers use a decimal comma and a dot for thousands (`1.234,50` is 1234.5). Applies to float / double / decimal fields. Default false. |
| `delimiter` | string (nullable) | Field separator, one character; `\t` or `tab` for a tab. Default `,` (tab for `tsv`). |
| `encoding` | string (nullable) | Text encoding, e.g. `utf-8` (default), `latin-1`, `cp1252`, `utf8-lossy` (replace undecodable bytes instead of failing). |
| `skip_rows` | integer (nullable) | Lines to skip above the header row. Default 0. |
| `has_header` | boolean (nullable) | Whether the first row (after `skip_rows`) names the columns. Default true; when false, columns are matched to `model.fields` by position. |
| `quote_char` | string (nullable) | Quote character around a field that contains the delimiter. Default `"`. |
| `null_values` | list[string] (nullable) | Strings read as null, e.g. `["", "N/A", "-"]`. |
| `comment_prefix` | string (nullable) | Lines starting with this are skipped, e.g. `#`. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## ExcelOptions

Options for `format: xlsx` / `xls` / `excel`.

| key | type | notes |
|---|---|---|
| `archive_member` | string (nullable) | Which members of a `.zip` to read, as a glob, e.g. `orders_*.csv`. Default: every member with the format's extension (a README is not data). `.gz` files need no option. |
| `implied_decimals` | map[string → integer] (nullable) | Digits after an implied decimal point, per field, e.g. `{amount: 2}` reads `12345` as 123.45 (mainframe and BACS layouts). |
| `date_formats` | map[string → string] (nullable) | Date / timestamp pattern per field, Spark/Java style, e.g. `{signup_date: yyyyMMdd, paid_at: "dd/MM/yyyy HH:mm:ss"}`. Default: ISO 8601 (`2026-10-01`, `2026-10-01 09:00:00`, `2026-10-01T09:00:00Z`). |
| `decimal_comma` | boolean (nullable) | Numbers use a decimal comma and a dot for thousands (`1.234,50` is 1234.5). Applies to float / double / decimal fields. Default false. |
| `sheet_name` | string (nullable) | The sheet (tab) to read, by name. Default: the first sheet. A name the workbook does not have fails the run. |
| `header_row` | integer (nullable) | The row that holds the column names, counting from 1. Default 1; rows above it are skipped (titles, notes). |
| `skip_footer` | integer (nullable) | Rows to drop at the bottom (totals, notes). Default 0. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## JsonOptions

Options for `format: json` / `ndjson` / `jsonl`.

| key | type | notes |
|---|---|---|
| `archive_member` | string (nullable) | Which members of a `.zip` to read, as a glob, e.g. `orders_*.csv`. Default: every member with the format's extension (a README is not data). `.gz` files need no option. |
| `implied_decimals` | map[string → integer] (nullable) | Digits after an implied decimal point, per field, e.g. `{amount: 2}` reads `12345` as 123.45 (mainframe and BACS layouts). |
| `date_formats` | map[string → string] (nullable) | Date / timestamp pattern per field, Spark/Java style, e.g. `{signup_date: yyyyMMdd, paid_at: "dd/MM/yyyy HH:mm:ss"}`. Default: ISO 8601 (`2026-10-01`, `2026-10-01 09:00:00`, `2026-10-01T09:00:00Z`). |
| `decimal_comma` | boolean (nullable) | Numbers use a decimal comma and a dot for thousands (`1.234,50` is 1234.5). Applies to float / double / decimal fields. Default false. |
| `multiline` | boolean (nullable) | true: each file is ONE JSON document (an array or object, possibly over many lines). false: one document per line. Default: detected from the file. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## XmlOptions

Options for `format: xml`.

| key | type | notes |
|---|---|---|
| `archive_member` | string (nullable) | Which members of a `.zip` to read, as a glob, e.g. `orders_*.csv`. Default: every member with the format's extension (a README is not data). `.gz` files need no option. |
| `implied_decimals` | map[string → integer] (nullable) | Digits after an implied decimal point, per field, e.g. `{amount: 2}` reads `12345` as 123.45 (mainframe and BACS layouts). |
| `date_formats` | map[string → string] (nullable) | Date / timestamp pattern per field, Spark/Java style, e.g. `{signup_date: yyyyMMdd, paid_at: "dd/MM/yyyy HH:mm:ss"}`. Default: ISO 8601 (`2026-10-01`, `2026-10-01 09:00:00`, `2026-10-01T09:00:00Z`). |
| `decimal_comma` | boolean (nullable) | Numbers use a decimal comma and a dot for thousands (`1.234,50` is 1234.5). Applies to float / double / decimal fields. Default false. |
| `row_tag` | string (nullable) | Element name of one record, matched at any depth, e.g. `order`. Default: the repeated children of the root element. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## FixedWidthOptions

Options for `format: fixed_width`.

| key | type | notes |
|---|---|---|
| `archive_member` | string (nullable) | Which members of a `.zip` to read, as a glob, e.g. `orders_*.csv`. Default: every member with the format's extension (a README is not data). `.gz` files need no option. |
| `implied_decimals` | map[string → integer] (nullable) | Digits after an implied decimal point, per field, e.g. `{amount: 2}` reads `12345` as 123.45 (mainframe and BACS layouts). |
| `date_formats` | map[string → string] (nullable) | Date / timestamp pattern per field, Spark/Java style, e.g. `{signup_date: yyyyMMdd, paid_at: "dd/MM/yyyy HH:mm:ss"}`. Default: ISO 8601 (`2026-10-01`, `2026-10-01 09:00:00`, `2026-10-01T09:00:00Z`). |
| `decimal_comma` | boolean (nullable) | Numbers use a decimal comma and a dot for thousands (`1.234,50` is 1234.5). Applies to float / double / decimal fields. Default false. |
| `columns` | list[FixedWidthColumn] (nullable) | The layout: `{name, start, width}` per column, `start` counting from 1 as layout specs do. Alternative to `range` on each model field; wins when both are set. |
| `record_length` | integer (nullable) | Fixed record size in characters, for files with no line breaks (mainframe). A record of a different length is quarantined. Default: one record per line. |
| `encoding` | string (nullable) | Text encoding, e.g. `utf-8` (default), `cp037` (EBCDIC), `latin-1`. |
| `skip_rows` | integer (nullable) | Header records to skip. Default 0. |
| `skip_footer` | integer (nullable) | Trailer records to skip. Default 0. |
| `strip` | boolean (nullable) | Trim padding spaces from every value. Default true. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## AvroOptions

Options for `format: avro`.

| key | type | notes |
|---|---|---|
| `archive_member` | string (nullable) | Which members of a `.zip` to read, as a glob, e.g. `orders_*.csv`. Default: every member with the format's extension (a README is not data). `.gz` files need no option. |
| `implied_decimals` | map[string → integer] (nullable) | Digits after an implied decimal point, per field, e.g. `{amount: 2}` reads `12345` as 123.45 (mainframe and BACS layouts). |
| `date_formats` | map[string → string] (nullable) | Date / timestamp pattern per field, Spark/Java style, e.g. `{signup_date: yyyyMMdd, paid_at: "dd/MM/yyyy HH:mm:ss"}`. Default: ISO 8601 (`2026-10-01`, `2026-10-01 09:00:00`, `2026-10-01T09:00:00Z`). |
| `decimal_comma` | boolean (nullable) | Numbers use a decimal comma and a dot for thousands (`1.234,50` is 1234.5). Applies to float / double / decimal fields. Default false. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## ParquetOptions

Options for `format: parquet`.

| key | type | notes |
|---|---|---|
| `archive_member` | string (nullable) | Which members of a `.zip` to read, as a glob, e.g. `orders_*.csv`. Default: every member with the format's extension (a README is not data). `.gz` files need no option. |
| `implied_decimals` | map[string → integer] (nullable) | Digits after an implied decimal point, per field, e.g. `{amount: 2}` reads `12345` as 123.45 (mainframe and BACS layouts). |
| `date_formats` | map[string → string] (nullable) | Date / timestamp pattern per field, Spark/Java style, e.g. `{signup_date: yyyyMMdd, paid_at: "dd/MM/yyyy HH:mm:ss"}`. Default: ISO 8601 (`2026-10-01`, `2026-10-01 09:00:00`, `2026-10-01T09:00:00Z`). |
| `decimal_comma` | boolean (nullable) | Numbers use a decimal comma and a dot for thousands (`1.234,50` is 1234.5). Applies to float / double / decimal fields. Default false. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## TableOptions

Options for `format: delta` / `iceberg`: none yet.

| key | type | notes |
|---|---|---|
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## DocumentOptions

Options for document formats read by `extraction` (`pdf`, `docx`, …): none yet.

| key | type | notes |
|---|---|---|
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## DatabaseOptions

Options for `type: database` (PostgreSQL, MySQL, SQL Server / Azure SQL, SQLite, …).

| key | type | notes |
|---|---|---|
| `fetch_size` | integer (nullable) | Rows per chunk: the result is read in chunks of this size, so a large table never has to fit in memory at once. Default: read in one go. |
| `partition_column` | string (nullable) | Numeric or date column to split the read on, for a parallel read. Use with `partition_num`. |
| `partition_num` | integer (nullable) | Number of parallel partitions for `partition_column`. |
| `partition_lower_bound` | integer \| number \| string (nullable) | Lowest `partition_column` value. Default: the column's minimum. |
| `partition_upper_bound` | integer \| number \| string (nullable) | Highest `partition_column` value. Default: the column's maximum. |
| `cdc_provider` | "azuresql" \| "azure_sql" \| "sqlserver" \| "mssql" (nullable) | With `load_mode: cdc`: read the database's own change log (inserts, updates AND deletes) instead of a watermark column. SQL Server / Azure SQL native CDC. Each row gets `_lakelogic_cdc_op` (insert / update / delete) and `_lakelogic_cdc_ts` (commit time). |
| `cdc_capture_instance` | string (nullable) | The CDC capture instance `sys.sp_cdc_enable_table` created, e.g. `dbo_rides`. Default: `dataset` with `.` replaced by `_`. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## MongoDbOptions

Options for `type: database` with a `mongodb://` or `mongodb+srv://` path: MongoDB, Atlas, Azure Cosmos DB (MongoDB API), Amazon DocumentDB.

| key | type | notes |
|---|---|---|
| `database` | string (nullable) | Database name. Default: the one in the connection string's path. |
| `filter` | object (free-form) (nullable) | A MongoDB query document, applied by the server, e.g. `{status: {$ne: test}}`. |
| `projection` | object (free-form) (nullable) | Fields to include (1) or leave out (0), e.g. `{items: 0}`. |
| `batch_size` | integer (nullable) | Documents fetched per round trip. Default 1000. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## SftpOptions

Options for `type: sftp` (`path: sftp://user@host[:port]/dir`), plus the options of the file `format` it reads.

| key | type | notes |
|---|---|---|
| `username` | string (nullable) | Login name, when not in `path`. Default: env `LAKELOGIC_SFTP_USER`. |
| `password` | string (nullable) | Login password. Must be an environment reference (`env:VAR` or `${ENV:VAR}`), never the value. Default: env `LAKELOGIC_SFTP_PASSWORD`. |
| `private_key_path` | string (nullable) | Path to a private key file (key login). Default: env `LAKELOGIC_SFTP_KEY`. |
| `known_hosts` | string (nullable) | known_hosts file used to verify the server. Default `~/.ssh/known_hosts`; an explicit null turns host verification off (not recommended). |
| `staging_path` | string (nullable) | Folder the files are downloaded into before they are read - by the same reader, with the same format options, as a landing folder. Required on Spark: a path the cluster can read (a Volume or lakehouse Files folder). Default elsewhere: a local temporary folder. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## KafkaOptions

Options for `type: stream` with `kind: kafka`: any Kafka-protocol broker (Apache Kafka, Confluent, Redpanda, Amazon MSK).

| key | type | notes |
|---|---|---|
| `kind` | "kafka" | **required** · `kafka`. |
| `brokers` | string | **required** · Broker list `host:port[,host:port]`; a literal or `env:VAR`. |
| `topic` | string (nullable) | The topic. Default: `source.path`. |
| `group_id` | string (nullable) | Consumer group name. Optional: offsets are kept in the checkpoint either way. |
| `starting_offsets` | "earliest" \| "latest" (nullable) | Where a FIRST run starts: `earliest` (default) or `latest`. Later runs continue from the checkpoint. |
| `checkpoint` | string (nullable) | Where the read position is kept. Polars / DuckDB: a SQLite file; Spark: a folder beside it (`<name>_spark/`). Default `_checkpoints/<dataset>` next to the contract. |
| `batch_size` | integer (nullable) | Events per micro-batch (Polars / DuckDB). Default 1000. |
| `workers` | integer (nullable) | Parallel stream sinks for one topic (1–16). Worker `i` reads the partitions where `partition % workers == i`, with its own checkpoint; run one process per worker with `LAKELOGIC_STREAM_WORKER=i`. Changing it resumes each partition from where it was. Default 1. |
| `trigger` | "available_now" \| "continuous" \| "processing_time" (nullable) | `available_now` (default): read everything there now, then stop — for scheduled jobs. `continuous`: keep running and read new events as they arrive. |
| `processing_time` | string (nullable) | Spark with `trigger: continuous`: how often a micro-batch runs, e.g. `30 seconds` (default). |
| `max_offsets_per_trigger` | integer (nullable) | Spark only: cap on events per micro-batch. Default: no cap. |
| `security_protocol` | "PLAINTEXT" \| "SSL" \| "SASL_PLAINTEXT" \| "SASL_SSL" (nullable) | How to connect. Default `PLAINTEXT` (a local broker). |
| `sasl_mechanism` | "PLAIN" \| "SCRAM-SHA-256" \| "SCRAM-SHA-512" (nullable) | SASL login method. `PLAIN` works on every engine; `SCRAM-SHA-256` / `SCRAM-SHA-512` on Polars and DuckDB only. |
| `sasl_username` | string (nullable) | SASL user; a literal or `env:VAR`. |
| `sasl_password` | string (nullable) | SASL password. Must be an environment reference (`env:VAR` or `${ENV:VAR}`), never the value. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## EventHubsOptions

Options for `type: stream` with `kind: eventhubs`: Azure Event Hubs through its Kafka endpoint.

| key | type | notes |
|---|---|---|
| `kind` | "eventhubs" | **required** · `eventhubs`. |
| `connection_string` | string | **required** · The Event Hubs namespace connection string. Must be an environment reference (`env:VAR` or `${ENV:VAR}`), never the value. |
| `topic` | string (nullable) | The event hub name. Default: `source.path`. |
| `brokers` | string (nullable) | Override of the address taken from the connection string (`<namespace>.servicebus.windows.net:9093`). |
| `group_id` | string (nullable) | Consumer group name. Optional. |
| `starting_offsets` | "earliest" \| "latest" (nullable) | Where a FIRST run starts: `earliest` (default) or `latest`. Later runs continue from the checkpoint. |
| `checkpoint` | string (nullable) | Where the read position is kept. Polars / DuckDB: a SQLite file; Spark: a folder beside it (`<name>_spark/`). Default `_checkpoints/<dataset>` next to the contract. |
| `batch_size` | integer (nullable) | Events per micro-batch (Polars / DuckDB). Default 1000. |
| `trigger` | "available_now" \| "continuous" \| "processing_time" (nullable) | `available_now` (default): read everything there now, then stop — for scheduled jobs. `continuous`: keep running and read new events as they arrive. |
| `processing_time` | string (nullable) | Spark with `trigger: continuous`: how often a micro-batch runs, e.g. `30 seconds` (default). |
| `max_offsets_per_trigger` | integer (nullable) | Spark only: cap on events per micro-batch. Default: no cap. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## DeltaStreamOptions

Options for `type: stream` with `kind: delta`: read a Delta table as a stream (Spark Structured Streaming), each micro-batch processed and written with its position kept in the checkpoint.

| key | type | notes |
|---|---|---|
| `kind` | "delta" | **required** · `delta`. |
| `table` | string (nullable) | The table to stream from, e.g. `catalog.schema.bronze_events`. Default: `source.path`. |
| `checkpoint` | string (nullable) | Where the read position is kept. Polars / DuckDB: a SQLite file; Spark: a folder beside it (`<name>_spark/`). Default `_checkpoints/<dataset>` next to the contract. |
| `trigger` | "available_now" \| "continuous" \| "processing_time" (nullable) | `available_now` (default): read everything there now, then stop — for scheduled jobs. `continuous`: keep running and read new events as they arrive. |
| `processing_time` | string (nullable) | Spark with `trigger: continuous`: how often a micro-batch runs, e.g. `30 seconds` (default). |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## IcebergStreamOptions

Options for `type: stream` with `kind: iceberg`: read an Iceberg table as a stream (Spark Structured Streaming over its appended snapshots), each micro-batch processed and written with its position kept in the checkpoint.

| key | type | notes |
|---|---|---|
| `kind` | "iceberg" | **required** · `iceberg`. |
| `table` | string (nullable) | The table to stream from, e.g. `catalog.schema.bronze_events`. Default: `source.path`. |
| `checkpoint` | string (nullable) | Where the read position is kept. Polars / DuckDB: a SQLite file; Spark: a folder beside it (`<name>_spark/`). Default `_checkpoints/<dataset>` next to the contract. |
| `trigger` | "available_now" \| "continuous" \| "processing_time" (nullable) | `available_now` (default): read everything there now, then stop — for scheduled jobs. `continuous`: keep running and read new events as they arrive. |
| `processing_time` | string (nullable) | Spark with `trigger: continuous`: how often a micro-batch runs, e.g. `30 seconds` (default). |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## FileStreamOptions

Options for `type: stream` with `kind: files`: read a landing folder as a stream (Spark Structured Streaming; Auto Loader on Databricks).

| key | type | notes |
|---|---|---|
| `kind` | "files" | **required** · `files`. |
| `checkpoint` | string (nullable) | Where the read position is kept. Polars / DuckDB: a SQLite file; Spark: a folder beside it (`<name>_spark/`). Default `_checkpoints/<dataset>` next to the contract. |
| `trigger` | "available_now" \| "continuous" \| "processing_time" (nullable) | `available_now` (default): read everything there now, then stop — for scheduled jobs. `continuous`: keep running and read new events as they arrive. |
| `processing_time` | string (nullable) | Spark with `trigger: continuous`: how often a micro-batch runs, e.g. `30 seconds` (default). |
| `header` | boolean (nullable) | CSV: the first line names the columns. Default `true`. |
| `delimiter` | string (nullable) | CSV: the field separator. Default `,`. |
| `multiline` | boolean (nullable) | JSON: each file is one document (or an array), not one record per line. |
| `max_files_per_trigger` | integer (nullable) | At most this many new files per micro-batch. |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## KinesisStreamOptions

Options for `type: stream` with `kind: kinesis`: read an Amazon Kinesis data stream of JSON records with Databricks' built-in source (Spark on Databricks only; elsewhere use `kind: kafka` with AWS MSK).

| key | type | notes |
|---|---|---|
| `kind` | "kinesis" | **required** · `kinesis`. |
| `stream` | string (nullable) | The Kinesis stream. Default: `source.path`. |
| `region` | string | **required** · The AWS region, e.g. `eu-west-1` (`env:VAR` allowed). |
| `starting_position` | "earliest" \| "latest" (nullable) | Where a first run starts: `earliest` (default) or `latest`. |
| `role_arn` | string (nullable) | An IAM role the compute assumes to read the stream. |
| `access_key_id` | string (nullable) | AWS access key id, as `env:VAR` (with `secret_access_key`). |
| `secret_access_key` | string (nullable) | AWS secret access key, as `env:VAR`. Never a literal. |
| `checkpoint` | string (nullable) | Where the read position is kept. Polars / DuckDB: a SQLite file; Spark: a folder beside it (`<name>_spark/`). Default `_checkpoints/<dataset>` next to the contract. |
| `trigger` | "available_now" \| "continuous" \| "processing_time" (nullable) | `available_now` (default): read everything there now, then stop — for scheduled jobs. `continuous`: keep running and read new events as they arrive. |
| `processing_time` | string (nullable) | Spark with `trigger: continuous`: how often a micro-batch runs, e.g. `30 seconds` (default). |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## PubSubStreamOptions

Options for `type: stream` with `kind: pubsub`: read a Google Pub/Sub subscription of JSON messages with Databricks' built-in source (Spark on Databricks only; elsewhere use `kind: kafka` with Google Managed Kafka).

| key | type | notes |
|---|---|---|
| `kind` | "pubsub" | **required** · `pubsub`. |
| `subscription` | string (nullable) | The subscription to read. Default: `source.path`. |
| `topic` | string (nullable) | The topic it subscribes to. Default: the subscription. |
| `project` | string | **required** · The Google Cloud project, e.g. `rideflow-dev` (`env:VAR` allowed). |
| `credentials_json` | string (nullable) | A service account key file's JSON, as `env:VAR` (one secret holds the whole key). Without it the compute's own identity is used. |
| `checkpoint` | string (nullable) | Where the read position is kept. Polars / DuckDB: a SQLite file; Spark: a folder beside it (`<name>_spark/`). Default `_checkpoints/<dataset>` next to the contract. |
| `trigger` | "available_now" \| "continuous" \| "processing_time" (nullable) | `available_now` (default): read everything there now, then stop — for scheduled jobs. `continuous`: keep running and read new events as they arrive. |
| `processing_time` | string (nullable) | Spark with `trigger: continuous`: how often a micro-batch runs, e.g. `30 seconds` (default). |
| `engine_options` | object (free-form) (nullable) | Engine-specific extras, passed through as they are and not checked. The only free-form corner of `options`; prefer a declared key when one exists. |

Unknown keys rejected.

## DltSourceConfig

DLT-specific source configuration, embedded in SourceConfig.

| key | type | notes |
|---|---|---|
| `source` | string (nullable) |  |
| `resource` | string (nullable) |  |
| `base_url` | string (nullable) |  |
| `endpoints` | list[DltEndpointConfig] (nullable) |  |
| `credentials` | map[string → string] |  |
| `auth` | DltAuthConfig (nullable) |  |
| `write_disposition` | string | default `"replace"` |
| `max_table_nesting` | integer | default `1` |

Unknown keys rejected.

## SourcePartition

Date-partitioned landing directory configuration.

| key | type | notes |
|---|---|---|
| `format` | string | **required** |
| `lookback_days` | integer (nullable) |  |
| `start_date` | string (nullable) |  |
| `end_date` | string (nullable) |  |
| `file_pattern` | string (nullable) |  |

Unknown keys rejected.

## FactConfig

Kimball Fact Table Automated Governance.

| key | type | notes |
|---|---|---|
| `type` | string | **required** |
| `milestone_dates` | list[string] |  |

Unknown keys rejected.

## DeletionConfig

Delete detection for a source that sends complete snapshots and never a delete signal.

| key | type | notes |
|---|---|---|
| `strategy` | "snapshot_reconcile" | **required** · `snapshot_reconcile`: every load is the COMPLETE current set. A key present in the table (and not already deleted) but absent from the load is deleted - flagged with `soft_delete_column` (reason `missing_from_snapshot`), or removed when that is not set. A deleted key that appears again is restored (flag set back to false). |
| `max_delete_ratio` | number | default `0.2` · Safety stop: when a load would delete more than this share of the current records, the run FAILS and deletes nothing. An empty or truncated file must never wipe a table. Raise it only for a source that really does shrink that much. |
| `scope` | list[string] | Columns a load covers when each file holds only part of the table (e.g. one `country` per file): only records whose scope values appear in the load are reconciled. Empty: the load covers the whole table. |

Unknown keys rejected.

## SecondaryTarget

A dual-write destination executed after the primary materialization.

| key | type | notes |
|---|---|---|
| `format` | string (nullable) |  |
| `table_name` | string (nullable) |  |
| `fail_on_error` | boolean (nullable) |  |
| `dlt_destination` | string (nullable) |  |
| `dlt_credentials` | any (nullable) |  |
| `dlt_dataset_name` | string (nullable) |  |
| `path` | string (nullable) |  |
| `mode` | string (nullable) |  |

Unknown keys rejected.

## DatabaseWrite

How ``format: database`` writes a batch.

| key | type | notes |
|---|---|---|
| `on_conflict` | "error" \| "ignore" (nullable) | Append only: on a duplicate key, `error` (default) or `ignore` (needs primary_key). |
| `only_changed` | boolean (nullable) | Merge: leave rows whose values have not changed untouched (default true). |
| `batch_size` | integer (nullable) | Rows per bulk-load chunk (default 100000). |
| `create_table` | boolean (nullable) | Create the table from the data when it is missing (default true). |
| `allow_empty_overwrite` | boolean (nullable) | Overwrite with 0 rows empties the table only when true (default false). |

Unknown keys rejected.

## MatchTable

Another table whose records are matched: one of the contract's ``links``.

| key | type | notes |
|---|---|---|
| `link` | string | **required** · The name of an entry in `links`. |
| `key` | string (nullable) | The column that identifies a record here. Default: the same column as `match.key`. |
| `fields` | map[string → string] | Where this table names a column differently: `{first_name: given_name}`. |

Unknown keys rejected.

## MatchField

One field to compare, and how.

| key | type | notes |
|---|---|---|
| `field` | string | **required** |
| `using` | "exact" \| "similar_text" \| "person_name" \| "date" | default `"exact"` · `exact`: same or not. `similar_text`: word order and small differences forgiven (company names). `person_name`: misspellings and initials forgiven. `date`: day and month swapped, or one digit wrong, earns part of the points. |
| `points` | number (nullable) | `rules` only. The points of all fields add up to 100. |
| `ignore` | list[string] | `similar_text` only. Words that say nothing, such as `ltd`. |

Unknown keys rejected.

## MatchGuard

A pair that breaks a guard is never joined automatically, whatever it scored.

| key | type | notes |
|---|---|---|
| `field` | string | **required** · One of the fields in `compare`. |
| `is` | "different" \| "clearly_different" (nullable) | `different`: both filled in and not the same. `clearly_different`: more than a misspelling or an initial apart. |
| `years_apart` | integer (nullable) | Dates this many years or more apart. |

Unknown keys rejected.

## LineItemsConfig

One row per ITEM of a document (an invoice's lines) instead of one row per document.

| key | type | notes |
|---|---|---|
| `fields` | list[string] | **required** · The output fields read once per item. Every other output field is read once per document and repeated on each of its rows. |
| `number_column` | string | default `"item_number"` · Integer column holding the item's position in its document (1, 2, 3...). With the document's path it identifies a row. Declare it in `model.fields`. |

Unknown keys rejected.

## EscalateConfig

The model that reads a document LakeLogic's own reader read badly.

| key | type | notes |
|---|---|---|
| `provider` | string | **required** · A model provider (openai, anthropic, xai, ...). |
| `model` | string | **required** · The model, named: never `auto`. |
| `below_confidence` | number | default `0.9` · The share of the contract's fields LakeLogic must find. Below it, the model reads the document. |
| `send` | "auto" \| "text" \| "picture" | default `"auto"` · `auto`: the picture of a scan or photo when the provider's models read pictures, the text of anything else. `text`: OCR text only. `picture`: always the picture. |

Unknown keys rejected.

## PreprocessingConfig

Preprocessing pipeline for raw unstructured files before LLM extraction.

| key | type | notes |
|---|---|---|
| `content_type` | string | **required** |
| `ocr` | object (free-form) (nullable) |  |
| `transcription` | object (free-form) (nullable) |  |
| `frame_extraction` | object (free-form) (nullable) |  |
| `chunking` | object (free-form) (nullable) |  |
| `file_column` | string (nullable) |  |
| `text_output_column` | string | default `"_extracted_text"` |

Unknown keys rejected.

## RetryConfig

Retry configuration for LLM API calls.

| key | type | notes |
|---|---|---|
| `max_attempts` | integer | default `3` |
| `backoff` | string | default `"exponential"` |
| `initial_delay` | number | default `1.0` |

Unknown keys rejected.

## ConfidenceConfig

Configuration for HOW extraction confidence is scored.

| key | type | notes |
|---|---|---|
| `enabled` | boolean | default `true` |
| `method` | string | default `"field_completeness"` |
| `column` | string | default `"_lakelogic_extraction_confidence"` |
| `consistency_runs` | integer | default `3` |

Unknown keys rejected.

## QualityRule

Row-level or dataset-level quality rule.

| key | type | notes |
|---|---|---|
| `name` | string | **required** |
| `sql` | string | **required** |
| `category` | string (nullable) |  |
| `description` | string (nullable) |  |
| `severity` | string | default `"high"` |
| `phase` | string | default `"pre"` |
| `must_be_between` | list[number] (nullable) |  |
| `must_be_less_than` | number (nullable) |  |
| `must_be_greater_than` | number (nullable) |  |

Unknown keys rejected.

## RowRuleNotNull

Business-friendly not-null rule.

| key | type | notes |
|---|---|---|
| `not_null` | string \| object (free-form) \| list[string \| object (free-form)] | **required** |

Unknown keys rejected.

## RowRuleAcceptedValues

Business-friendly accepted values rule.

| key | type | notes |
|---|---|---|
| `accepted_values` | object (free-form) | **required** |

Unknown keys rejected.

## RowRuleRegexMatch

Business-friendly regex match rule.

| key | type | notes |
|---|---|---|
| `regex_match` | object (free-form) | **required** |

Unknown keys rejected.

## RowRuleRange

Business-friendly range rule.

| key | type | notes |
|---|---|---|
| `range` | object (free-form) | **required** |

Unknown keys rejected.

## RowRuleReferentialIntegrity

Business-friendly referential integrity rule.

| key | type | notes |
|---|---|---|
| `referential_integrity` | object (free-form) | **required** |

Unknown keys rejected.

## RowRuleLifecycleWindow

Business-friendly lifecycle window rule.

| key | type | notes |
|---|---|---|
| `lifecycle_window` | object (free-form) | **required** |

Unknown keys rejected.

## DatasetRuleUnique

No two rows may share the value(s) of the named column(s).

| key | type | notes |
|---|---|---|
| `unique` | string \| list[string] \| UniqueRuleSpec | **required** |
| `name` | string (nullable) | Rule name; default `<columns>_unique`. |
| `severity` | string (nullable) | critical \| high (default) \| medium \| low. error, warning and info are read as high, medium and low. |
| `category` | string (nullable) | Defaults to `uniqueness`. |
| `description` | string (nullable) |  |

Unknown keys rejected.

## DatasetRuleNullRatio

Business-friendly null ratio rule.

| key | type | notes |
|---|---|---|
| `null_ratio` | object (free-form) | **required** |
| `name` | string | Stable human-readable identifier for the dataset rule. |

Unknown keys rejected.

## DatasetRuleRowCountBetween

Business-friendly row count rule.

| key | type | notes |
|---|---|---|
| `row_count_between` | object (free-form) | **required** |
| `name` | string | Stable human-readable identifier for the dataset rule. |

Unknown keys rejected.

## TransformationRename

Rename a column prior to validation.

| key | type | notes |
|---|---|---|
| `from` | string (nullable) |  |
| `to` | string (nullable) |  |
| `mappings` | map[string → string] (nullable) |  |

Unknown keys rejected.

## TransformationDerive

Derive a new field from a SQL expression.

| key | type | notes |
|---|---|---|
| `field` | string | **required** |
| `sql` | string | **required** |
| `sql_duckdb` | string (nullable) |  |
| `sql_spark` | string (nullable) |  |

Unknown keys rejected.

## TransformationLookup

Lookup/join enrichment configuration.

| key | type | notes |
|---|---|---|
| `field` | string | **required** |
| `reference` | string | **required** |
| `on` | string | **required** |
| `key` | string | **required** |
| `value` | string | **required** |
| `default_value` | any (nullable) |  |

Unknown keys rejected.

## TransformationFilter

Row-level filter expressed in SQL.

| key | type | notes |
|---|---|---|
| `sql` | string | **required** |

Unknown keys rejected.

## TransformationDeduplicate

Deduplication rule configuration.

| key | type | notes |
|---|---|---|
| `on` | list[string] |  |
| `sort_by` | list[string] | **required** · Columns determining which duplicate survives, applied with `order`. Required: without it the survivor is undefined and engine-dependent. |
| `order` | string | default `"desc"` |
| `blank_keys` | "quarantine" \| "keep" | default `"quarantine"` · What happens to rows whose dedup key is blank (ANY key column is null). A blank key is never a duplicate of another blank key, so these rows are never grouped or collapsed. `quarantine` (default) routes them to quarantine under the rule `<key>_required_for_dedup` (composite keys joined with `__`), unless a not-null rule on every key column already quarantines them; `keep` passes them through ungrouped. |
| `superseded` | "drop" \| "keep" | default `"drop"` · What happens to the rows `sort_by` ranks below the first in each key. `drop` (default) removes them and counts them. `keep` writes them to the superseded table (`superseded_{table}`, beside the quarantine table and stored the same way), each with its rank and the kept row's `sort_by` values. Superseded rows failed nothing: they are not quarantine, never count as quarantined and alert nobody. |
| `by` | list[string] |  |

Unknown keys rejected.

## TransformationDeduplicateByLatest

DEPRECATED — use ``deduplicate`` with ``sort_by``.

| key | type | notes |
|---|---|---|
| `key_columns` | list[string] |  |
| `timestamp_column` | string (nullable) |  |

Unknown keys rejected.

## TransformationSelect

Select a subset of columns.

| key | type | notes |
|---|---|---|
| `columns` | list[string] | **required** |

Unknown keys rejected.

## TransformationDrop

Drop columns by name.

| key | type | notes |
|---|---|---|
| `columns` | list[string] | **required** |

Unknown keys rejected.

## TransformationCast

Cast columns to specific types.

| key | type | notes |
|---|---|---|
| `columns` | map[string → string] | **required** |

Unknown keys rejected.

## TransformationTrim

Trim whitespace from fields.

| key | type | notes |
|---|---|---|
| `fields` | list[string] | **required** |
| `side` | string | default `"both"` |

Unknown keys rejected.

## TransformationLower

Lower-case string fields.

| key | type | notes |
|---|---|---|
| `fields` | list[string] | **required** |

Unknown keys rejected.

## TransformationUpper

Upper-case string fields.

| key | type | notes |
|---|---|---|
| `fields` | list[string] | **required** |

Unknown keys rejected.

## TransformationCoalesce

Coalesce multiple fields into a single output.

| key | type | notes |
|---|---|---|
| `field` | string | **required** |
| `sources` | list[string] |  |
| `default` | any (nullable) |  |
| `output` | string (nullable) |  |

Unknown keys rejected.

## TransformationSplit

Split a string field into an array.

| key | type | notes |
|---|---|---|
| `field` | string | **required** |
| `delimiter` | string | default `","` |
| `output` | string (nullable) |  |

Unknown keys rejected.

## TransformationExplode

Explode an array field into multiple rows.

| key | type | notes |
|---|---|---|
| `field` | string | **required** |
| `output` | string (nullable) |  |

Unknown keys rejected.

## TransformationMapValues

Map input values to output values.

| key | type | notes |
|---|---|---|
| `field` | string | **required** |
| `mapping` | object (free-form) | **required** |
| `default` | any (nullable) |  |
| `output` | string (nullable) |  |

Unknown keys rejected.

## TransformationRollup

Aggregate data and retain rollup lineage keys.

| key | type | notes |
|---|---|---|
| `group_by` | list[string] |  |
| `aggregations` | map[string → string] |  |
| `keys` | string \| list[string] (nullable) |  |
| `key_expr` | string (nullable) |  |
| `rollup_keys_column` | string (nullable) | default `"_lakelogic_rollup_keys"` |
| `rollup_keys_count_column` | string (nullable) | default `"_lakelogic_rollup_keys_count"` |
| `upstream_run_id_column` | string (nullable) | default `"_upstream_lakelogic_run_id"` |
| `upstream_run_ids_column` | string (nullable) | default `"_upstream_lakelogic_run_ids"` |
| `distinct` | boolean | default `true` |

Unknown keys rejected.

## TransformationJoin

Join a reference table to enrich multiple fields.

| key | type | notes |
|---|---|---|
| `reference` | string | **required** |
| `on` | string | **required** |
| `key` | string | **required** |
| `fields` | list[string] | **required** |
| `type` | string | default `"left"` |
| `prefix` | string (nullable) |  |
| `defaults` | object (free-form) |  |

Unknown keys rejected.

## TransformationPivot

Pivot rows into columns using conditional aggregation.

| key | type | notes |
|---|---|---|
| `id_vars` | list[string] |  |
| `pivot_col` | string (nullable) |  |
| `pivot_cols` | list[string] (nullable) |  |
| `value_col` | string (nullable) |  |
| `value_cols` | list[string] (nullable) |  |
| `values` | list[any] |  |
| `pivot_values` | list[any] (nullable) |  |
| `agg` | string | default `"first"` |
| `aggs` | map[string → string] |  |
| `fill_value` | any (nullable) |  |
| `separator` | string | default `"_"` |
| `name_template` | string (nullable) |  |
| `value_aliases` | map[string → string] |  |

Unknown keys rejected.

## TransformationUnpivot

Unpivot columns into rows.

| key | type | notes |
|---|---|---|
| `id_vars` | list[string] |  |
| `value_vars` | list[string] |  |
| `value_cols` | list[string] (nullable) |  |
| `key_field` | string | default `"key"` |
| `value_field` | string | default `"value"` |
| `include_nulls` | boolean | default `false` |
| `value_aliases` | map[string → string] |  |

Unknown keys rejected.

## TransformationJsonExtract

Extract a scalar value from a JSON string column.

| key | type | notes |
|---|---|---|
| `field` | string | **required** |
| `source` | string | **required** |
| `path` | string | **required** |
| `cast` | string (nullable) |  |

Unknown keys rejected.

## TransformationDateRangeExplode

Explode each row into one row per calendar day in [start_col, end_col].

| key | type | notes |
|---|---|---|
| `output` | string | **required** |
| `start_col` | string | **required** |
| `end_col` | string (nullable) |  |
| `interval` | string | default `"1d"` |

Unknown keys rejected.

## TransformationBucket

Map a numeric (or string) column into labelled bands.

| key | type | notes |
|---|---|---|
| `field` | string | **required** |
| `source` | string | **required** |
| `bins` | list[TransformationBucketBin] |  |
| `default` | any (nullable) |  |

Unknown keys rejected.

## TransformationDateDiff

Compute the integer difference between two date/timestamp columns.

| key | type | notes |
|---|---|---|
| `field` | string | **required** |
| `from_col` | string | **required** |
| `to_col` | string | **required** |
| `unit` | string | default `"days"` |

Unknown keys rejected.

## ServiceLevelObjective

Service-level objective definition.

| key | type | notes |
|---|---|---|
| `description` | string (nullable) |  |
| `threshold` | string \| number (nullable) |  |
| `field` | string (nullable) |  |

Unknown keys rejected.

## RowCountSLO

Row count SLO for individual contracts.

| key | type | notes |
|---|---|---|
| `min_rows` | integer (nullable) |  |
| `max_rows` | integer (nullable) |  |
| `check_field` | string | default `"counts_good"` |
| `skip_reprocess_days` | integer | default `3` |
| `description` | string (nullable) |  |

Unknown keys rejected.

## DocumentQuarantine

When rejected DOCUMENTS fail the run.

| key | type | notes |
|---|---|---|
| `fail_above_rejected` | number | default `0.5` · The run fails when more than this share of the documents (0 to 1) is rejected. `1` never fails it. |
| `over_at_least` | integer | default `10` · The fewest documents the share is judged on. A smaller batch is counted with the most recent documents before it; with too few even then, the run goes on. |

Unknown keys rejected.

## Notification

Notification channel configuration.

| key | type | notes |
|---|---|---|
| `type` | string | default `"apprise"` |
| `target` | string (nullable) |  |
| `targets` | list[string] (nullable) |  |
| `on_events` | list[string] |  |
| `subject_template` | string (nullable) |  |
| `subject_template_file` | string (nullable) |  |
| `message_template` | string (nullable) |  |
| `message_template_file` | string (nullable) |  |
| `body_template` | string (nullable) |  |
| `body_template_file` | string (nullable) |  |
| `template_context` | object (free-form) |  |
| `to` | string (nullable) |  |
| `channel` | string (nullable) |  |
| `url` | string (nullable) |  |

Unknown keys rejected.

## ForeignKeyRef

Declaration of a foreign-key relationship on a field.

| key | type | notes |
|---|---|---|
| `contract` | string | **required** |
| `column` | string | **required** |
| `severity` | string | default `"high"` |

Unknown keys rejected.

## FixedWidthColumn

One column of a fixed-width layout.

| key | type | notes |
|---|---|---|
| `name` | string | **required** · Column name; matches a `model.fields` name. |
| `start` | integer | **required** · First character position, counting from 1. |
| `width` | integer | **required** · Number of characters. |

Unknown keys rejected.

## DltEndpointConfig

Single REST API endpoint configuration for dlt.

| key | type | notes |
|---|---|---|
| `name` | string | **required** |
| `path` | string | **required** |
| `params` | object (free-form) |  |
| `paginator` | string (nullable) |  |
| `paginator_config` | object (free-form) (nullable) |  |
| `data_selector` | string (nullable) |  |
| `incremental` | DltIncrementalConfig (nullable) |  |
| `primary_key` | string \| list[string] (nullable) |  |

Unknown keys rejected.

## DltAuthConfig

How the REST API is signed in to.

| key | type | notes |
|---|---|---|
| `type` | "api_key" \| "bearer" \| "http_basic" \| "oauth2_client_credentials" | **required** |
| `name` | string (nullable) |  |
| `location` | "header" \| "query" (nullable) |  |
| `access_token_url` | string (nullable) |  |

Unknown keys rejected.

## UniqueRuleSpec

The mapping form of a ``unique`` rule: exactly one of ``field`` (one column) or ``columns`` (a composite key), plus optional labels.

| key | type | notes |
|---|---|---|
| `field` | string (nullable) | One column that must be unique. |
| `columns` | list[string] (nullable) | Columns whose combination must be unique (a composite key). `fields` is accepted as an alias. |
| `name` | string (nullable) | Rule name; default `<columns>_unique`. |
| `severity` | string (nullable) | critical \| high (default) \| medium \| low. error, warning and info are read as high, medium and low. |
| `category` | string (nullable) | Defaults to `uniqueness`. |
| `description` | string (nullable) |  |
| `fields` | list[string] (nullable) | Columns whose combination must be unique (a composite key). `fields` is accepted as an alias. |

Unknown keys rejected.

## TransformationBucketBin

A single range/equality bin for TransformationBucket.

| key | type | notes |
|---|---|---|
| `label` | string | **required** |
| `lt` | number (nullable) |  |
| `lte` | number (nullable) |  |
| `gt` | number (nullable) |  |
| `gte` | number (nullable) |  |
| `eq` | any (nullable) |  |

Unknown keys rejected.

## DltIncrementalConfig

Read only records changed since the last run (dlt's incremental cursor).

| key | type | notes |
|---|---|---|
| `cursor_path` | string | **required** |
| `initial_value` | string (nullable) |  |
| `start_param` | string (nullable) |  |

Unknown keys rejected.
