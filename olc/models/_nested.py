"""Standalone Open Lakehouse Contract model shapes (public).

Ported verbatim (field declarations only) from the LakeLogic reference runtime so
the open schema can be regenerated from PUBLIC code with no private dependency.
Runtime validators/methods are intentionally omitted — they do not affect the
emitted JSON Schema. The schema-drift gate proves this port stays faithful.

DO NOT hand-edit piecemeal: keep it a faithful projection of the reference shapes.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, Tuple, Union, get_args

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator


class Info(BaseModel):
    """Contract metadata such as title, version, and ownership."""

    title: str
    table_name: Optional[str] = None
    version: str = "1.0.0"
    description: Optional[str] = None
    owner: Optional[str] = None
    contact: Optional[Union[str, Dict[str, str]]] = None
    target_layer: Optional[str] = None
    status: Optional[str] = None
    classification: Optional[str] = None
    domain: Optional[str] = None
    system: Optional[str] = None
    # The data product that PUBLISHES this contracted output: a product ``id`` declared in the
    # owning domain's ``_domain.yaml`` ``products:`` list. A stable id, not the display name, so
    # renaming a product never breaks a contract. Optional: unassigned and supporting assets are
    # legitimate. Plain strings here because the lenient runtime re-uses this model; the slug
    # format is enforced on the strict ``OLCContractV1`` path.
    data_product: Optional[str] = None
    # Which of that product's ``expected_outputs`` this contract implements (an output ``id``).
    data_product_output: Optional[str] = None


class SchemaPolicy(BaseModel):
    """Schema enforcement rules for unknown and evolving fields."""

    evolution: Literal[
        "strict", "append", "merge", "overwrite", "compatible", "allow"
    ] = "allow"
    unknown_fields: Literal["quarantine", "drop", "allow"] = "allow"


class PostIngestionConfig(BaseModel):
    """Landing zone lifecycle policy — what to do with source files after
    successful Bronze ingestion.

    Actions:
      delete  — remove source files after commit (zero-retention)
      archive — move source files to archive_path after commit
      retain  — leave source files in place (default / no-op)

    Where archived files go. ``archive_path`` is a ROOT, not a folder: the runtime adds the
    entity and the outcome beneath it, so one system-level root serves every entity::

        <archive_path>/<table>/success/<path relative to the landing folder>
        <archive_path>/<table>/error/<path relative to the landing folder>

    ``on_error`` says what happens to the files of a load that FAILED while being read:
      retain  — leave them in the landing folder (default)
      move    — move them to ``<archive_path>/<table>/error/``; needs an ``archive_path``
                (or the system's ``storage.archive_path``), whatever ``action`` is.
    A file is an error when it cannot be read or parsed. Rows that fail quality rules are
    not file errors: they go to quarantine and the file is cleaned up as usual.

    Safety guarantees:
      - Cleanup only executes AFTER a successful Bronze Delta commit.
      - If cleanup fails, the pipeline still succeeds (unless
        cleanup_is_blocking is True).
      - Cleanup failures are logged as warnings for manual intervention.

    Example YAML (system-level default)::

        server:
          bronze:
            post_ingestion:
              action: delete
              cleanup_is_blocking: false

    Example YAML (contract-level with archive)::

        source:
          post_ingestion:
            action: archive
            archive_path: "/archive/crm/customers"
    """

    action: Literal["delete", "archive", "retain"] = "retain"
    cleanup_is_blocking: bool = False
    archive_path: Optional[str] = None
    on_error: Literal["retain", "move"] = "retain"


class Environment(BaseModel):
    """Environment-specific path/format overrides."""

    path: str
    format: Optional[str] = None


class SourcePartition(BaseModel):
    """Date-partitioned landing directory configuration.

    Limits file globbing to only the relevant date partitions instead
    of scanning the entire landing directory.

    Example YAML::

        source:
          path: "{landing_root}/events"
          partition:
            format: "y_%Y/m_%m/d_%d"   # strftime tokens
            lookback_days: 3
    """

    model_config = ConfigDict(extra="allow")
    format: str
    lookback_days: Optional[int] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    file_pattern: Optional[str] = None


class DltIncrementalConfig(BaseModel):
    """Read only records changed since the last run (dlt's incremental cursor).

    ``cursor_path`` is the record field that changes; ``start_param`` the query parameter the
    API filters on (omit it when a ``params`` value carries ``{incremental.start_value}``);
    ``initial_value`` where the first run starts. The run log keeps the position between runs.
    """

    model_config = ConfigDict(extra="allow")
    cursor_path: str
    initial_value: Optional[str] = None
    start_param: Optional[str] = None


class DltEndpointConfig(BaseModel):
    """Single REST API endpoint configuration for dlt.

    ``paginator_config`` is dlt's paginator (``type``: single_page, offset, page_number,
    header_link, json_link, cursor, plus that type's settings); ``data_selector`` the dotted path
    to the list of records in the response; ``primary_key`` the record's key.
    """

    model_config = ConfigDict(extra="allow")
    name: str
    path: str
    params: Dict[str, Any] = Field(default_factory=dict)
    paginator: Optional[str] = None
    paginator_config: Optional[Dict[str, Any]] = None
    data_selector: Optional[str] = None
    incremental: Optional[DltIncrementalConfig] = None
    primary_key: Optional[Union[str, List[str]]] = None


class DltAuthConfig(BaseModel):
    """How the REST API is signed in to. The values come from ``credentials`` (``${NAME}``
    filled from the environment), never written here.

    * ``api_key`` - ``credentials.api_key`` sent in the header (or query) ``name``;
    * ``bearer`` - ``credentials.token``;
    * ``http_basic`` - ``credentials.username`` / ``password``;
    * ``oauth2_client_credentials`` - ``credentials.client_id`` / ``client_secret`` exchanged at
      ``access_token_url``.
    """

    model_config = ConfigDict(extra="allow")
    type: Literal["api_key", "bearer", "http_basic", "oauth2_client_credentials"]
    name: Optional[str] = None
    location: Optional[Literal["header", "query"]] = None
    access_token_url: Optional[str] = None


class DltSourceConfig(BaseModel):
    """DLT-specific source configuration, embedded in SourceConfig.

    Supports two modes:

    Mode 1 — Verified Source::

        source:
          type: dlt
          dlt:
            source: stripe_analytics
            resource: charges
            credentials:
              api_key: ${STRIPE_API_KEY}

    Mode 2 — Declarative REST API::

        source:
          type: dlt
          dlt:
            base_url: https://api.example.com/v1/
            credentials:
              api_key: ${API_KEY}
            endpoints:
              - name: users
                path: users
                params:
                  limit: 100
    """

    model_config = ConfigDict(extra="allow")
    source: Optional[str] = None
    resource: Optional[str] = None
    base_url: Optional[str] = None
    endpoints: Optional[List[DltEndpointConfig]] = None
    credentials: Dict[str, str] = Field(default_factory=dict)
    auth: Optional[DltAuthConfig] = None
    write_disposition: str = "replace"
    max_table_nesting: int = 1


#: The closed set of ``source.type`` values. One definition: the reference framework
#: imports it (it does not keep its own list), and its dispatch is tested against it.
SourceType = Literal[
    "landing", "stream", "table", "delta", "iceberg", "database", "dlt", "sftp"
]

#: What each ``source.type`` reads. Emitted into the JSON schema next to the ``enum``.
SOURCE_TYPE_DESCRIPTIONS: Dict[str, str] = {
    "landing": "Files in a landing directory or object store (CSV, JSON, JSONL, Parquet), "
    "selected by `path` + `pattern`, parsed per `format`.",
    "stream": "A file or table location read in micro-batches, advanced by `watermark_field`.",
    "table": "An upstream lakehouse table: a catalog name or a `table:` reference in `path`.",
    "delta": "A Delta table directory, read by `path` without a catalog.",
    "iceberg": "An Iceberg table directory, read by `path` without a catalog.",
    "database": "A relational database, read by `query` over a connection in `options`.",
    "dlt": "An HTTP API or a dlt verified source, declared in the `dlt` block.",
    "sftp": "Files on an SFTP server: `path` is sftp://user@host[:port]/dir; auth in `options`.",
}

SOURCE_TYPES: Tuple[str, ...] = get_args(SourceType)
assert set(SOURCE_TYPES) == set(SOURCE_TYPE_DESCRIPTIONS), (
    "every source type needs a description"
)


class SourceConfig(BaseModel):
    """Source acquisition settings. ``type`` selects the kind (see ``SOURCE_TYPES``)."""

    model_config = ConfigDict(extra="allow")
    type: SourceType = Field(
        description="The kind of source. One of: "
        + "; ".join(f"`{k}`: {v}" for k, v in SOURCE_TYPE_DESCRIPTIONS.items()),
        json_schema_extra={
            "enumDescriptions": [SOURCE_TYPE_DESCRIPTIONS[k] for k in SOURCE_TYPES]
        },
    )
    query: Optional[str] = None
    path: Optional[str] = None
    format: Optional[str] = None
    options: Optional[Dict[str, Any]] = None
    load_mode: str = "full"
    pattern: Optional[str] = None
    watermark_field: Optional[str] = None
    cdc_op_field: Optional[str] = None
    cdc_delete_values: List[str] = Field(default_factory=list)
    cdc_timestamp_field: Optional[str] = None
    dlt: Optional[DltSourceConfig] = None
    partition: Optional[SourcePartition] = None
    empty_behavior: Optional[Literal["skip", "fail"]] = None
    watermark_strategy: Optional[str] = "max_target"
    target_path: Optional[str] = None
    lookback: Optional[str] = None
    from_date: Optional[str] = None
    to_date: Optional[str] = None
    pipeline_log_table: Optional[str] = None
    pipeline_name: Optional[str] = None
    manifest_path: Optional[str] = None
    watermark_date_parts: Optional[Union[List[str], Dict[str, str]]] = None
    partition_filters: Dict[str, Any] = Field(default_factory=dict)
    flatten_nested: Union[bool, List[str]] = False
    post_ingestion: Optional[PostIngestionConfig] = None
    _SOURCE_KNOWN_KEYS: set = {
        "type",
        "query",
        "path",
        "format",
        "load_mode",
        "pattern",
        "watermark_field",
        "cdc_op_field",
        "cdc_delete_values",
        "cdc_timestamp_field",
        "partition",
        "options",
        "watermark_strategy",
        "target_path",
        "lookback",
        "from_date",
        "to_date",
        "pipeline_log_table",
        "pipeline_name",
        "manifest_path",
        "watermark_date_parts",
        "partition_filters",
        "flatten_nested",
        "dlt",
        "post_ingestion",
    }


class Link(BaseModel):
    """Reference dataset link (file path or table name).

    Load-time subsetting (link only a *portion* of the referenced data):
      • ``columns`` — column projection (load only these columns).
      • ``filter``  — a PORTABLE SQL boolean predicate (WHERE clause) applied at
                      load time on every engine, e.g. ``status = 'active'``. Keeps
                      "one contract, any engine" intact; composes with ``columns``.
      • ``query``   — an ENGINE-SPECIFIC full ``SELECT`` escape hatch for the linked
                      dataset (joins/aggregates/renames at load). Powerful but its
                      SQL dialect may not port across engines — use ``filter`` when
                      portability matters. ``{link}`` refers to the loaded dataset.
    """

    name: str
    path: Optional[str] = None
    type: str = "parquet"
    table: Optional[str] = None
    broadcast: bool = False
    columns: List[str] = Field(default_factory=list)
    filter: Optional[str] = None  # portable SQL WHERE predicate (subset rows at load)
    query: Optional[str] = None  # engine-specific SELECT escape hatch (not portable)


class TransformationRename(BaseModel):
    """Rename a column prior to validation."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")
    from_name: Optional[str] = Field(default=None, alias="from")
    to_name: Optional[str] = Field(default=None, alias="to")
    mappings: Optional[Dict[str, str]] = None


class TransformationDerive(BaseModel):
    """Derive a new field from a SQL expression.

    ``sql`` is the default/Spark expression.  When running on a different
    engine you can supply an engine-specific override:

    * ``sql_duckdb`` — used by the Polars and DuckDB adapters.
    * ``sql_spark`` — explicit Spark override (falls back to ``sql``).
    """

    field: str
    sql: str
    sql_duckdb: Optional[str] = None
    sql_spark: Optional[str] = None


class TransformationLookup(BaseModel):
    """Lookup/join enrichment configuration."""

    field: str
    reference: str
    on: str
    key: str
    value: str
    default_value: Optional[Any] = None


class TransformationFilter(BaseModel):
    """Row-level filter expressed in SQL."""

    sql: str


class TransformationDeduplicate(BaseModel):
    """Deduplication rule configuration.

    ``sort_by`` is REQUIRED. A deduplicate discards rows, so "which duplicate
    survives" is a business decision the contract must state. When it is absent an
    implementation has to invent a survivor — first row read, lexicographically
    smallest, newest file — and every such choice silently destroys data on the
    strength of a rule nobody wrote down. Worse, the choice differs between engines,
    so the same contract yields different tables on different platforms, which is
    precisely what this specification exists to prevent.

    Conformance: OLC-T-002 requires a contract without ``sort_by`` to be REFUSED.
    """

    model_config = ConfigDict(
        populate_by_name=True,
        # `on` accepts the alias `by`, which pydantic cannot express in the emitted
        # `required` list — it drops the field entirely, so a raw JSON-Schema
        # validator would accept a deduplicate with NO key at all. Only pydantic
        # enforced it, meaning the published schema was weaker than the model and
        # any third-party implementation validating against the schema alone would
        # let a keyless dedup through. `anyOf` states the real rule: one spelling or
        # the other must be present.
        json_schema_extra={
            "anyOf": [{"required": ["on"]}, {"required": ["by"]}],
        },
    )
    on: List[str] = Field(validation_alias=AliasChoices("on", "by"))
    sort_by: List[str] = Field(
        min_length=1,
        description=(
            "Columns determining which duplicate survives, applied with `order`. "
            "Required: without it the survivor is undefined and engine-dependent."
        ),
    )
    order: str = "desc"
    blank_keys: Literal["quarantine", "keep"] = Field(
        default="quarantine",
        description=(
            "What happens to rows whose dedup key is blank (ANY key column is null). "
            "A blank key is never a duplicate of another blank key, so these rows are "
            "never grouped or collapsed. `quarantine` (default) routes them to "
            "quarantine under the rule `<key>_required_for_dedup` (composite keys "
            "joined with `__`), unless a not-null rule on every key column already "
            "quarantines them; `keep` passes them through ungrouped."
        ),
    )
    superseded: Literal["drop", "keep"] = Field(
        default="drop",
        description=(
            "What happens to the rows `sort_by` ranks below the first in each key. `drop` "
            "(default) removes them and counts them. `keep` writes them to the superseded table "
            "(`superseded_{table}`, beside the quarantine table and stored the same way), each "
            "with its rank and the kept row's `sort_by` values. Superseded rows failed nothing: "
            "they are not quarantine, never count as quarantined and alert nobody."
        ),
    )


class TransformationDeduplicateByLatest(BaseModel):
    """DEPRECATED — use ``deduplicate`` with ``sort_by``.

    This shorthand adds no expressiveness: it is exactly
    ``deduplicate(on=key_columns, sort_by=[timestamp_column], order="desc")``, with
    ``order`` pinned so it cannot express "keep the earliest row", "keep the highest
    version", or a multi-column tie-break.

    What it did add was a SECOND spelling of the ordering field —
    ``timestamp_column`` here versus ``sort_by`` there — and authors reliably reach
    for the wrong one on the wrong op, where it is dropped at parse time. One
    operation, one spelling.

    Retained (and still covered by OLC-T-001) because published contracts use it;
    it is no longer recommended anywhere.
    """

    # `extra="allow"` is deliberate ONLY for backward compatibility with contracts
    # already in the wild — do not copy this to new shapes; it silently accepts
    # misspelled fields.
    model_config = ConfigDict(extra="allow")
    key_columns: List[str] = Field(default_factory=list)
    timestamp_column: Optional[str] = None


class TransformationSelect(BaseModel):
    """Select a subset of columns."""

    columns: List[str]


class TransformationDrop(BaseModel):
    """Drop columns by name."""

    columns: List[str]


class TransformationCast(BaseModel):
    """Cast columns to specific types."""

    columns: Dict[str, str]


class TransformationTrim(BaseModel):
    """Trim whitespace from fields."""

    fields: List[str]
    side: str = "both"


class TransformationLower(BaseModel):
    """Lower-case string fields."""

    fields: List[str]


class TransformationUpper(BaseModel):
    """Upper-case string fields."""

    fields: List[str]


class TransformationCoalesce(BaseModel):
    """Coalesce multiple fields into a single output."""

    field: str
    sources: List[str] = Field(default_factory=list)
    default: Optional[Any] = None
    output: Optional[str] = None


class TransformationSplit(BaseModel):
    """Split a string field into an array."""

    field: str
    delimiter: str = ","
    output: Optional[str] = None


class TransformationExplode(BaseModel):
    """Explode an array field into multiple rows."""

    field: str
    output: Optional[str] = None


class TransformationMapValues(BaseModel):
    """Map input values to output values."""

    field: str
    mapping: Dict[str, Any]
    default: Optional[Any] = None
    output: Optional[str] = None


class TransformationRollup(BaseModel):
    """Aggregate data and retain rollup lineage keys."""

    group_by: List[str] = Field(default_factory=list)
    aggregations: Dict[str, str] = Field(default_factory=dict)
    keys: Optional[Union[str, List[str]]] = None
    key_expr: Optional[str] = None
    rollup_keys_column: Optional[str] = "_lakelogic_rollup_keys"
    rollup_keys_count_column: Optional[str] = "_lakelogic_rollup_keys_count"
    upstream_run_id_column: Optional[str] = "_upstream_lakelogic_run_id"
    upstream_run_ids_column: Optional[str] = "_upstream_lakelogic_run_ids"
    distinct: bool = True


class TransformationJoin(BaseModel):
    """Join a reference table to enrich multiple fields."""

    reference: str
    on: str
    key: str
    fields: List[str]
    type: str = "left"
    prefix: Optional[str] = None
    defaults: Dict[str, Any] = Field(default_factory=dict)


class TransformationPivot(BaseModel):
    """Pivot rows into columns using conditional aggregation."""

    model_config = ConfigDict(extra="allow")
    id_vars: List[str] = Field(default_factory=list)
    pivot_col: Optional[str] = None
    pivot_cols: Optional[List[str]] = None
    value_col: Optional[str] = None
    value_cols: Optional[List[str]] = None
    values: List[Any] = Field(default_factory=list)
    pivot_values: Optional[List[Any]] = None
    agg: str = "first"
    aggs: Dict[str, str] = Field(default_factory=dict)
    fill_value: Optional[Any] = None
    separator: str = "_"
    name_template: Optional[str] = None
    value_aliases: Dict[str, str] = Field(default_factory=dict)


class TransformationUnpivot(BaseModel):
    """Unpivot columns into rows."""

    model_config = ConfigDict(extra="allow")
    id_vars: List[str] = Field(default_factory=list)
    value_vars: List[str] = Field(default_factory=list)
    value_cols: Optional[List[str]] = None
    key_field: str = "key"
    value_field: str = "value"
    include_nulls: bool = False
    value_aliases: Dict[str, str] = Field(default_factory=dict)


class TransformationBucketBin(BaseModel):
    """A single range/equality bin for TransformationBucket."""

    label: str
    lt: Optional[float] = None
    lte: Optional[float] = None
    gt: Optional[float] = None
    gte: Optional[float] = None
    eq: Optional[Any] = None


class TransformationBucket(BaseModel):
    """
    Map a numeric (or string) column into labelled bands.

    Compiles to a standard SQL CASE expression — identical across all engines.

    YAML example::

        - phase: post
          bucket:
            field: price_band
            source: pricing_price
            bins:
              - lt: 250000
                label: sub_250k
              - lt: 500000
                label: 250k_500k
              - lt: 1000000
                label: 500k_1m
            default: 1m_plus
    """

    field: str
    source: str
    bins: List[TransformationBucketBin] = Field(default_factory=list)
    default: Optional[Any] = None


class TransformationJsonExtract(BaseModel):
    """
    Extract a scalar value from a JSON string column.

    Engine-agnostic: Polars uses str.json_path_match, DuckDB uses ->> operator,
    Spark uses get_json_object.

    YAML example::

        - phase: post
          json_extract:
            field: location_latitude
            source: location_coordinates
            path: "$.latitude"
            cast: float
    """

    field: str
    source: str
    path: str
    cast: Optional[str] = None


class TransformationDateRangeExplode(BaseModel):
    """
    Explode each row into one row per calendar day in [start_col, end_col].

    The output column receives successive date values. If end_col is omitted
    or null the current date is used as the upper bound.

    Engine-agnostic: Polars uses pl.date_range + explode,
    DuckDB uses generate_series + unnest.

    YAML example::

        - phase: post
          date_range_explode:
            output: snapshot_date
            start_col: creation_date
            end_col: deleted_at       # nullable — defaults to today when null
    """

    output: str
    start_col: str
    end_col: Optional[str] = None
    interval: str = "1d"


class TransformationDateDiff(BaseModel):
    """
    Compute the integer difference between two date/timestamp columns.

    The YAML spec is engine-agnostic; each adapter emits the dialect-correct
    SQL (DATEDIFF, DATE_PART, etc.).

    YAML example::

        - phase: post
          date_diff:
            field: listing_age_days
            from_col: creation_date
            to_col: event_date
            unit: days
    """

    field: str
    from_col: str
    to_col: str
    unit: str = "days"


class Transformation(BaseModel):
    """Transformation step (SQL or structured)."""

    model_config = ConfigDict(extra="allow")
    rename: Optional[TransformationRename] = None
    derive: Optional[TransformationDerive] = None
    lookup: Optional[TransformationLookup] = None
    filter: Optional[TransformationFilter] = None
    deduplicate: Optional[TransformationDeduplicate] = None
    deduplicate_by_latest: Optional[TransformationDeduplicateByLatest] = None
    select: Optional[TransformationSelect] = None
    drop: Optional[TransformationDrop] = None
    cast: Optional[TransformationCast] = None
    trim: Optional[TransformationTrim] = None
    lower: Optional[TransformationLower] = None
    upper: Optional[TransformationUpper] = None
    coalesce: Optional[TransformationCoalesce] = None
    split: Optional[TransformationSplit] = None
    explode: Optional[TransformationExplode] = None
    map_values: Optional[TransformationMapValues] = None
    rollup: Optional[TransformationRollup] = None
    join: Optional[TransformationJoin] = None
    pivot: Optional[TransformationPivot] = None
    unpivot: Optional[TransformationUnpivot] = None
    json_extract: Optional[TransformationJsonExtract] = None
    date_range_explode: Optional[TransformationDateRangeExplode] = None
    bucket: Optional[TransformationBucket] = None
    date_diff: Optional[TransformationDateDiff] = None
    sql: Optional[str] = None
    phase: str = "post"


class RowRuleNotNull(BaseModel):
    """Business-friendly not-null rule."""

    not_null: Union[str, Dict[str, Any], List[Union[str, Dict[str, Any]]]]


class RowRuleAcceptedValues(BaseModel):
    """Business-friendly accepted values rule."""

    accepted_values: Dict[str, Any]


class RowRuleRegexMatch(BaseModel):
    """Business-friendly regex match rule."""

    regex_match: Dict[str, Any]


class RowRuleRange(BaseModel):
    """Business-friendly range rule."""

    range: Dict[str, Any]


class ForeignKeyRef(BaseModel):
    """
    Declaration of a foreign-key relationship on a field.

    Used in two places:
      1. ``FieldDefinition.foreign_key`` — field-level documentation + generator hint.
         The generator samples FK column values from the PK pool of the referenced contract.
      2. ``RowRuleReferentialIntegrity.referential_integrity`` — quality-rule payload
         that the DataProcessor evaluates at validation time.

    Contract YAML example
    ---------------------
    # Field-level (documentation + generator hint)
    schema:
      columns:
        - name: agent_id
          type: BIGINT
          foreign_key:
            contract: silver_agents   # LakeLogic contract name
            column:   agent_id        # PK column in that contract

    # Quality rule (validation)
    #
    # `reference` names a `links:` entry — a reference dataset the runtime loads and
    # makes queryable — and `key` is the column in it. These are the ONLY spellings the
    # engine reads. `contract:`/`column:` here produce NO rule: the block is dropped
    # (with a warning) and nothing is enforced, so a contract can look like it checks
    # referential integrity and check nothing. A contract name is not a reference;
    # nothing resolves one to a queryable table at rule-expansion time.
    quality:
      row_rules:
        - referential_integrity:
            field:     agent_id
            reference: silver_agents   # a links: entry name
            key:       agent_id        # the column in it
            severity:  critical

    dbt equivalent
    ---------------
    - name: agent_id
      tests:
        - relationships:
            to:    ref('agents')
            field: agent_id
    """

    contract: str
    column: str
    severity: str = "high"


class RowRuleReferentialIntegrity(BaseModel):
    """Business-friendly referential integrity rule."""

    referential_integrity: Dict[str, Any]


class RowRuleLifecycleWindow(BaseModel):
    """Business-friendly lifecycle window rule."""

    lifecycle_window: Dict[str, Any]


class UniqueRuleSpec(BaseModel):
    """The mapping form of a ``unique`` rule: exactly one of ``field`` (one column) or
    ``columns`` (a composite key), plus optional labels. Any other key is rejected, so a
    misspelling (``column:``) fails validation instead of producing no check."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        # The JSON Schema mirror of _one_key_form: exactly one of the key spellings.
        json_schema_extra={
            "oneOf": [
                {"required": ["field"]},
                {"required": ["columns"]},
                {"required": ["fields"]},
            ]
        },
    )

    field: Optional[str] = Field(
        default=None, description="One column that must be unique."
    )
    columns: Optional[List[str]] = Field(
        default=None,
        validation_alias=AliasChoices("columns", "fields"),
        description="Columns whose combination must be unique (a composite key). `fields` is accepted as an alias.",
    )
    name: Optional[str] = Field(
        default=None, description="Rule name; default `<columns>_unique`."
    )
    severity: Optional[str] = Field(
        default=None,
        description="critical | high (default) | medium | low. error, warning and info are read as high, medium and low.",
    )
    category: Optional[str] = Field(
        default=None, description="Defaults to `uniqueness`."
    )
    description: Optional[str] = None

    @model_validator(mode="after")
    def _one_key_form(self) -> "UniqueRuleSpec":
        if (self.field is None) == (not self.columns):
            raise ValueError(
                "a unique rule needs exactly one of `field` (one column) or `columns` (a list)"
            )
        return self


class DatasetRuleUnique(BaseModel):
    """No two rows may share the value(s) of the named column(s). A DATASET rule:
    write it under ``quality.dataset_rules``, never ``row_rules``.

    Three accepted forms::

        - unique: order_id                       # one column
        - unique: [order_id, line_no]            # composite key
        - unique: {field: email}                 # mapping: field | columns, + labels

    ``name``, ``severity``, ``category`` and ``description`` may sit beside ``unique`` or
    inside the mapping. A conforming runtime already checks ``primary_key`` is unique; a
    ``unique`` rule over exactly the key columns is that same check, not a second one.
    """

    model_config = ConfigDict(extra="forbid")

    unique: Union[str, List[str], UniqueRuleSpec]
    name: Optional[str] = Field(
        default=None, description="Rule name; default `<columns>_unique`."
    )
    severity: Optional[str] = Field(
        default=None,
        description="critical | high (default) | medium | low. error, warning and info are read as high, medium and low.",
    )
    category: Optional[str] = Field(
        default=None, description="Defaults to `uniqueness`."
    )
    description: Optional[str] = None

    def columns(self) -> List[str]:
        """The column(s) the rule covers, whatever form it was written in."""
        u = self.unique
        if isinstance(u, str):
            return [u]
        if isinstance(u, list):
            return list(u)
        return [u.field] if u.field else list(u.columns or [])

    def label(self, key: str) -> Optional[str]:
        """``name``/``severity``/``category``/``description``: beside ``unique`` wins, else inside it."""
        own = getattr(self, key)
        if own is not None:
            return own
        return (
            getattr(self.unique, key, None)
            if isinstance(self.unique, UniqueRuleSpec)
            else None
        )


class DatasetRuleNullRatio(BaseModel):
    """Business-friendly null ratio rule."""

    null_ratio: Dict[str, Any]


class DatasetRuleRowCountBetween(BaseModel):
    """Business-friendly row count rule."""

    row_count_between: Dict[str, Any]


class QualityRule(BaseModel):
    """Row-level or dataset-level quality rule."""

    name: str
    sql: str
    #: One of completeness | uniqueness | validity | consistency | accuracy. No default: a rule
    #: that names no category is unclassified, and must be visibly so.
    category: Optional[str] = None
    description: Optional[str] = None
    severity: str = "high"
    phase: str = "pre"
    must_be_between: Optional[List[float]] = None
    must_be_less_than: Optional[float] = None
    must_be_greater_than: Optional[float] = None


class Quality(BaseModel):
    """Quality rule groups for row and dataset checks."""

    enforce_required: bool = True
    fail_pipeline_on_dataset_error: bool = False
    #: What a failed DATASET rule does to the batch (everything one run reads). Row rules are
    #: unchanged: a failing row is quarantined and the rest carry on.
    #:   continue   - the batch is written; the failure is reported (default)
    #:   stop       - nothing is written and the run fails (= fail_pipeline_on_dataset_error: true)
    #:   quarantine - every row of the batch goes to quarantine with the failed rule as its
    #:                reason, nothing goes to the target, and the run carries on (2026-11-18:
    #:                "keep certain batch[es] and carry on" - a production need).
    quarantine_scope: List[str] = Field(
        default_factory=list,
        description=(
            "With `on_dataset_failure: quarantine`: set aside only the groups (by these columns, "
            "e.g. `[symbol]`) that fail a dataset rule; the rest of the batch is written. A NULL "
            "or NaN scope value is a group of its own."
        ),
    )
    on_dataset_failure: Optional[Literal["continue", "stop", "quarantine"]] = Field(
        default=None,
        description=(
            "What a failed dataset rule does to the batch: `continue` (write it, report the "
            "failure; default), `stop` (write nothing, fail the run; same as "
            "`fail_pipeline_on_dataset_error: true`), or `quarantine` (send every row of the "
            "batch to quarantine with the rule as the reason, write nothing to the target, and "
            "carry on). Row rules are not affected."
        ),
    )

    @model_validator(mode="after")
    def _one_failure_policy(self) -> "Quality":
        if self.fail_pipeline_on_dataset_error and self.on_dataset_failure not in (
            None,
            "stop",
        ):
            raise ValueError(
                "quality: fail_pipeline_on_dataset_error: true means on_dataset_failure: stop; "
                f"it cannot also be '{self.on_dataset_failure}'. Keep one of them."
            )
        return self

    @property
    def dataset_failure_policy(self) -> str:
        """The effective policy: ``on_dataset_failure``, else ``stop`` when the old flag is set,
        else ``continue``. The ONE reading every runtime should use."""
        if self.on_dataset_failure:
            return self.on_dataset_failure
        return "stop" if self.fail_pipeline_on_dataset_error else "continue"

    row_rules: List[
        Union[
            QualityRule,
            RowRuleNotNull,
            RowRuleAcceptedValues,
            RowRuleRegexMatch,
            RowRuleRange,
            RowRuleReferentialIntegrity,
            RowRuleLifecycleWindow,
        ]
    ] = Field(default_factory=list)
    dataset_rules: List[
        Union[
            QualityRule,
            DatasetRuleUnique,
            DatasetRuleNullRatio,
            DatasetRuleRowCountBetween,
        ]
    ] = Field(default_factory=list)


class Notification(BaseModel):
    """
    Notification channel configuration.

    Minimal usage — just ``target`` and ``on_events``::

        notifications:
          - target: "env:TEAMS_WEBHOOK"
            on_events: [quarantine, failure]

    The ``type`` field defaults to ``apprise`` which auto-detects the
    channel from the target URL scheme (``mailto://``, ``slack://``,
    ``msteams://``, etc.).  Set ``type`` explicitly only when using the
    legacy built-in adapters (``smtp``, ``sendgrid``, ``slack``,
    ``teams``, ``webhook``).
    """

    model_config = ConfigDict(populate_by_name=True, extra="allow")
    type: str = "apprise"
    target: Optional[str] = Field(
        default=None, alias=AliasChoices("target", "to", "channel", "url")
    )
    targets: Optional[List[str]] = None
    on_events: List[str] = Field(default_factory=lambda: ["quarantine", "failure"])
    subject_template: Optional[str] = None
    subject_template_file: Optional[str] = None
    message_template: Optional[str] = None
    message_template_file: Optional[str] = None
    body_template: Optional[str] = None
    body_template_file: Optional[str] = None
    template_context: Dict[str, Any] = Field(default_factory=dict)


class DocumentQuarantine(BaseModel):
    """When rejected DOCUMENTS fail the run. Only for a contract that reads documents.

    Documents arrive a few at a time, so one blurred photo can be a whole batch: a share alone
    cannot tell it from a supplier whose layout changed. Both numbers must be met::

        quarantine:
          documents:
            fail_above_rejected: 0.5   # more than half rejected
            over_at_least: 10          # counted over at least 10 documents

    A smaller batch is counted together with the documents of the runs before it. Below the
    limit the rejected documents wait in quarantine and the run goes on, marked `partial`.
    """

    model_config = ConfigDict(extra="forbid")
    fail_above_rejected: float = Field(
        default=0.5,
        ge=0,
        le=1,
        description="The run fails when more than this share of the documents (0 to 1) is rejected. "
        "`1` never fails it.",
    )
    over_at_least: int = Field(
        default=10,
        ge=1,
        description="The fewest documents the share is judged on. A smaller batch is counted with the "
        "most recent documents before it; with too few even then, the run goes on.",
    )


class Quarantine(BaseModel):
    """Quarantine settings and notification routing."""

    model_config = ConfigDict(extra="allow")
    target: Optional[str] = None
    table: Optional[str] = None
    location: Optional[str] = None
    enabled: bool = True
    include_error_reason: bool = True
    strict_notifications: bool = True
    fail_on_quarantine: bool = False
    documents: Optional[DocumentQuarantine] = Field(
        default=None,
        description="Only for a contract that reads documents (`extraction`): how many rejected "
        "documents fail the run. Default: more than half, over at least 10 documents.",
    )
    notifications_enabled: bool = True
    #: Where rejects are written: a table/file format (``delta``, ``parquet``, ``iceberg``, …)
    #: or ``dlt`` for a database (Postgres, SQL Server, …) through ``dlt_destination``.
    format: Optional[str] = None
    write_mode: str = "append"
    notifications: List[Notification] = Field(default_factory=list)
    # Declared, not merely tolerated (2026-11-18). The runtime already writes quarantine to a
    # database with ``format: dlt`` (lakelogic.core.quarantine reads these keys), but the
    # schema closed this object, so an editor flagged a Postgres quarantine as invalid.
    # Wherever data can be written, its rejects can be written too. Same keys as the target.
    dlt_destination: Optional[str] = Field(
        default=None,
        description=(
            "With `format: dlt`, the database rejects are written to: postgres, mssql, snowflake, duckdb, …"
        ),
    )
    dlt_credentials: Optional[Any] = Field(
        default=None,
        description=(
            "A secret reference for that database (`env:NAME`, `keyvault://…`), never a literal password."
        ),
    )
    dlt_dataset_name: Optional[str] = Field(
        default=None,
        description=(
            "The schema the quarantine table is written in. Default: `quarantine`."
        ),
    )
    dlt_pipeline_name: Optional[str] = Field(
        default=None,
        description=("The dlt pipeline name. Default: `lakelogic_<table>_quarantine`."),
    )
    connection: Optional[str] = Field(
        default=None,
        description=(
            "With `format: database`: a secret reference to the connection URL. Rows are appended."
        ),
    )
    write: Optional[DatabaseWrite] = None


class Profiling(BaseModel):
    """How a runtime profiles this contract's data (``lakelogic profile --contract``).

    Statistics only, never rows: row and null counts, distinct counts, min/max (withheld for
    columns the contract marks ``pii`` or ``classification``). ``full`` reads everything;
    ``sample`` reads ``sample_rows`` rows or ``sample_percent`` of the data, newest first
    (by a timestamp column) or at random. ``findings`` also runs the profile checks and lists
    confirmed issues, potential issues and control gaps. A runtime with telemetry configured
    may send the result to its observability service.
    """

    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    mode: Literal["full", "sample"] = "full"
    sample_rows: Optional[int] = Field(default=None, ge=1000, le=1_000_000)
    sample_percent: Optional[float] = Field(default=None, gt=0, le=100)
    sample_order: Literal["newest", "random"] = "newest"
    findings: bool = True

    @model_validator(mode="after")
    def _sample_size(self) -> "Profiling":
        if self.mode == "sample" and not (self.sample_rows or self.sample_percent):
            raise ValueError(
                "profiling.mode: sample needs sample_rows or sample_percent"
            )
        if self.sample_rows and self.sample_percent:
            raise ValueError("profiling: set sample_rows or sample_percent, not both")
        return self


class ServiceLevelObjective(BaseModel):
    """Service-level objective definition."""

    description: Optional[str] = None
    threshold: Optional[Union[str, float]] = None
    field: Optional[str] = None


class RowCountSLO(BaseModel):
    """Row count SLO for individual contracts.

    Validates that the output row count falls within expected bounds.
    Checked against the field specified by check_field (default: counts_good).

    When skip_reprocess_days is set and the reprocess date range exceeds that
    threshold, SLO checks and counts_source computation are skipped entirely
    to avoid expensive Spark wide-transformation actions on large backfills.
    """

    min_rows: Optional[int] = None
    max_rows: Optional[int] = None
    check_field: str = "counts_good"
    skip_reprocess_days: int = 3
    description: Optional[str] = None


class ServiceLevel(BaseModel):
    """Service-level settings for freshness, availability, row counts, and
    partition completeness.

    These are four different *units of measurement* and are easy to confuse, so each
    states what it is evaluated against:

    * ``freshness``    — how old the newest record may be (a time delta).
    * ``availability`` — **row-level**. The percentage of ROWS whose ``field`` is
      non-null, evaluated per run against the rows that run actually read. It says
      nothing about whether a file, an interval or a partition ever arrived.
    * ``row_count``    — run-level row-count bounds (see :class:`RowCountSLO`).
    * ``completeness`` — **partition-level**. The fraction of EXPECTED partitions
      that arrived for a partitioned source. It says nothing about the contents of
      the partitions that did arrive.

    ``availability`` and ``completeness`` are the pair most often mistaken for one
    another, and they are independent: a source can deliver every expected partition
    with a wholly null column (completeness 1.0, availability 0.0), or deliver one
    flawless hour out of twenty-four (availability 1.0, completeness ~0.04).
    """

    freshness: Optional[Union[str, ServiceLevelObjective]] = None
    availability: Optional[Union[float, ServiceLevelObjective]] = None
    row_count: Optional[RowCountSLO] = None
    completeness: Optional[Union[float, ServiceLevelObjective]] = Field(
        default=None,
        description=(
            "Partition completeness: the fraction (0.0-1.0) of EXPECTED partitions that "
            "must arrive for a partitioned source. Unlike `availability`, which is "
            "row-level, this is about whether an interval arrived at all -- the hole in "
            "the middle of a series that a check looking only at the newest record "
            "cannot see. "
            "DENOMINATOR: 'expected' means the intervals a seasonal baseline says ALWAYS "
            "deliver -- NOT every interval enumerated in the declared window. A source "
            "with genuinely idle intervals (a rideshare feed at 03:00) can therefore "
            "declare 1.0 and mean it. Were the denominator raw enumeration, every such "
            "contract would be forced to write 0.9 purely to stay quiet, and the number "
            "would stop meaning anything. "
            "GRAIN comes from `source.partition.format` (an `%H` token means hourly); "
            "there is no separate grain field. "
            "This is a COMMITMENT, not monitor tuning. Lookback, minimum history, "
            "tolerance for flaky intervals and alert routing are stateful and temporal, "
            "so they deliberately live in monitor configuration rather than in the "
            "contract, where a schedule change would silently make them wrong."
        ),
    )


class FieldDefinition(BaseModel):
    """Schema field definition."""

    name: str
    type: str
    required: bool = False
    pii: bool = False
    phi: bool = False
    sensitive: bool = False
    classification: Optional[str] = None
    description: Optional[str] = None
    rules: List[QualityRule] = Field(default_factory=list)
    accepted_values: Optional[List[Any]] = None
    value_names: Optional[Dict[str, List[str]]] = Field(
        None,
        description="Other words people use for each allowed value, e.g. `{failed: [rejected, not accepted]}`, "
        "so a question saying 'rejected' filters on `failed`. Keys are values of this column (its "
        "`accepted_values` when declared). Meaning only: it never changes what the quality check accepts.",
    )
    min: Optional[float] = None
    max: Optional[float] = None
    foreign_key: Optional[ForeignKeyRef] = None
    identifies: Optional[str] = Field(
        None,
        description="Business map: the concept this column identifies (e.g. `Customer`), by its "
        "name in the domain file's `concepts`. Optional; merging it confirms the mapping.",
    )
    role: Optional[str] = Field(
        None,
        description="Business map: the role the identified concept plays here, when one concept "
        "plays several (e.g. `payer`, `driver`). Optional.",
    )
    nullable: Optional[bool] = None
    milestone: bool = False
    generated: bool = False
    security_groups: List[str] = Field(default_factory=list)
    masking: Optional[str] = None
    masking_format: Optional[str] = None
    pii_vault: Optional[str] = None
    extraction_task: Optional[str] = Field(
        None,
        description="What extraction fills this field from. `metadata`: a labelled value read with "
        "a regex (the first `extraction_examples` entry) under `provider: document` or `regex`.",
    )
    extraction_examples: List[str] = Field(
        default_factory=list,
        description="Examples for extraction. Under `provider: document` the FIRST entry is the "
        "field's regex: the printed label then ONE capture group, e.g. "
        r"`Invoice\s*No\s*[:\t ]*\s*([A-Z]{3}-\d{4})`. An amount typed `decimal` and a "
        "date typed `date` are read as a document prints them (`1,250.00`, `2 November 2026`); for "
        "02/11/2026 see `extraction.date_order`.",
    )
    max_length: Optional[int] = None
    #: Fixed-width sources only (``source.format: fixed_width``): the field's character
    #: positions in each record, ``[start, end]`` — 0-based, end-exclusive, so ``[0, 1]`` is
    #: the first character. Ignored for every other format.
    range: Optional[List[int]] = None

    @model_validator(mode="after")
    def _value_names_name_allowed_values(self) -> "FieldDefinition":
        """A name for a value the column does not allow would map a question to nothing."""
        if self.value_names and self.accepted_values:
            allowed = {str(v) for v in self.accepted_values}
            unknown = sorted(k for k in self.value_names if str(k) not in allowed)
            if unknown:
                raise ValueError(
                    f"field '{self.name}': value_names names {', '.join(unknown)}, "
                    "which are not in its accepted_values"
                )
        return self


class Model(BaseModel):
    """Schema model definition."""

    fields: List[FieldDefinition] = Field(default_factory=list)
    grain: Optional[str] = None
    grain_key: List[str] = Field(default_factory=list)


class FactConfig(BaseModel):
    """
    Kimball Fact Table Automated Governance.

    Automatically injects pipeline constraints based on the defined Fact Table architecture:
    - accumulating_snapshot: ensures milestone dates are monotonically increasing
    - transaction: lock strategy to append
    - factless: asserts no metric columns exist

    YAML example::
        materialization:
          strategy: merge
          fact:
            type: accumulating_snapshot
            milestone_dates:
              - placed_date
              - shipped_date
    """

    type: str
    milestone_dates: List[str] = Field(default_factory=list)


# ── SCD2 vocabulary ─────────────────────────────────────────────────────────
#
# `materialization.scd2` is typed `Dict[str, Any]` and MUST stay that way: the
# reference runtime calls `scd2_cfg.get(...)` on this value directly, so turning it
# into a model would break a published package. The key set is therefore declared
# here as data instead, and the strict OLC v1 path checks incoming keys against it
# (`olc.models._strict_keys`). The lenient runtime model is untouched.
#
# Every key is optional — each one has a runtime default. The hazard this closes is
# the silent typo: an undeclared `track_column` (singular) is not "no tracking", it
# is *compare every column*, which cuts a new version on every load and grows the
# dimension without bound, from a contract that reads correctly and lints clean.
#
# Meanings below were read out of the reference runtime
# (`lakelogic/core/materialization.py`), not inferred from the names.

SCD2_KNOWN_KEYS: frozenset = frozenset(
    {
        # ── destination column NAMES (what the materializer injects) ──────────
        # These name columns in the target dimension; they do not select source
        # columns to read.
        "surrogate_key",  # SK column name. Default "_sk".
        "surrogate_key_strategy",  # "hash" (sha256 of pk|effective_from, 16 hex
        #                            chars — deterministic) or "uuid". Default "hash".
        "effective_from_field",  # version-start column name. Default "effective_from".
        "effective_to_field",  # version-end column name. Default "effective_to".
        "current_flag_field",  # boolean live-row column. Default "is_current".
        "version_column",  # 1-based per-key version counter. Default "_version".
        "change_reason_column",  # holds "initial_load" or the comma-joined names of
        #                          the columns that changed. Default "_change_reason".
        # ── change detection ──────────────────────────────────────────────────
        "track_columns",  # list[str]: only open a new version when one of these
        #                   columns actually changed. OMITTED (or misspelled) means
        #                   "every incoming row for a known key is a change".
        # ── which SOURCE column carries the change-event date ─────────────────
        # ALIAS GROUP (same meaning): `timestamp_field` and `change_date_field`.
        # `timestamp_field` wins when both are present; when neither is given the
        # value of `effective_from_field` is used as the source column name.
        "timestamp_field",
        "change_date_field",
        # ── sentinel written to the END column of an open/current row ─────────
        # ALIAS GROUP (same meaning): `end_date_default` and `effective_to_default`.
        # `end_date_default` wins by KEY PRESENCE (so an explicit null wins too).
        # Default "9999-12-31".
        "end_date_default",
        "effective_to_default",
        # ── start date for an initial load / a key's first appearance ─────────
        # ALIAS GROUP (same meaning): `start_date_default` and
        # `effective_from_default`. `start_date_default` wins by KEY PRESENCE.
        # Default "1900-01-01".
        "start_date_default",
        "effective_from_default",
        # ── determinism knob ──────────────────────────────────────────────────
        # NOT an alias of the start defaults, despite the name. This is the value
        # substituted for `datetime.now(UTC)`: it stamps `effective_from` when the
        # incoming frame carries neither the effective-from column nor a usable
        # change-date column, and closes rows superseded within a single batch.
        # Pin it to make a load reproducible.
        "default_effective_from",
        # ── batch hygiene ─────────────────────────────────────────────────────
        "merge_dedup_guard",  # bool: deduplicate incoming by primary key (latest by
        #                       change-date wins) before applying SCD2. Default false.
        #                       NOTE: some writer paths override this from the
        #                       materialization-level `merge_dedup_guard` flag.
        # ── nested block ──────────────────────────────────────────────────────
        "unknown_member",  # Kimball unknown-member row. Keys: see below.
    }
)

SCD2_UNKNOWN_MEMBER_KNOWN_KEYS: frozenset = frozenset(
    {
        # Keys of the nested `scd2.unknown_member` block (NOT top-level `scd2` keys).
        "enabled",  # bool: inject the unknown-member row. Default true in the
        #             dataframe paths; the Spark already-written-table path treats a
        #             missing value as false.
        "surrogate_key_value",  # SK value for the unknown row. Default "-1".
        "default_values",  # dict[column, value] for the unknown row's other columns.
    }
)


# ── SCD1 vocabulary ─────────────────────────────────────────────────────────
#
# A TYPE-1 dimension keeps one row per key, overwritten in place — but it still needs a
# surrogate key for facts to point at, and an unknown-member row for the facts whose key
# does not resolve. The reference runtime has written both from `materialization.scd1`
# under `strategy: merge` for some time (`_merge_frames`, `_spark_merge_dataframe`), and
# `_MAT_KNOWN_KEYS` already listed `scd1` — so the LENIENT model tolerated it while the
# canonical STRICT path, which walks declared fields, rejected the runtime's own feature.
# Declaring it is the alignment, the same one `secondary_targets` needed.
#
# Typed `Dict[str, Any]` for the same reason as `scd2`: the runtime calls `.get()` on it.
# Meanings read out of `lakelogic/core/materialization.py`, not inferred from the names.

SCD1_KNOWN_KEYS: frozenset = frozenset(
    {
        "surrogate_key",  # SK column name the materializer writes, placed FIRST in the
        #                   table. No default: without it no key is written.
        "surrogate_key_strategy",  # "hash" — sha256 of the PRIMARY KEY values joined with
        #                            "|", first 16 hex chars: deterministic, the same key
        #                            every run. Or "uuid" — a new value every run, which a
        #                            fact cannot point at stably. Default "hash".
        "unknown_member",  # Kimball unknown-member row. Keys: `SCD1_UNKNOWN_MEMBER_KNOWN_KEYS`.
        #                    Falls back to `materialization.unknown_member` when absent.
    }
)

#: The nested `scd1.unknown_member` block reads exactly the keys `scd2`'s does — the
#: runtime injects both through the same unknown-member routine.
SCD1_UNKNOWN_MEMBER_KNOWN_KEYS: frozenset = SCD2_UNKNOWN_MEMBER_KNOWN_KEYS


class SecondaryTarget(BaseModel):
    """A dual-write destination executed after the primary materialization.

    Implemented by the reference runtime (``_run_secondary_targets``) since before this
    model existed, and used by real contracts — but never declared, so the canonical
    standard rejected the very files the runtime writes. Modelling it is the alignment,
    not a new feature.
    """

    model_config = ConfigDict(extra="allow")

    format: Optional[str] = None
    table_name: Optional[str] = None
    fail_on_error: Optional[bool] = None
    dlt_destination: Optional[str] = None
    dlt_credentials: Optional[Any] = None
    dlt_dataset_name: Optional[str] = None
    path: Optional[str] = None
    mode: Optional[str] = None


class DeletionConfig(BaseModel):
    """Delete detection for a source that sends complete snapshots and never a delete signal.

    Example YAML (a bank's full daily settlement file):
        primary_key: [settlement_id]
        materialization:
          strategy: merge
          soft_delete_column: is_deleted
          soft_delete_time_column: deleted_at
          deletion:
            strategy: snapshot_reconcile
            max_delete_ratio: 0.2
    """

    model_config = ConfigDict(extra="forbid")
    strategy: Literal["snapshot_reconcile"] = Field(
        ...,
        description="`snapshot_reconcile`: every load is the COMPLETE current set. A key present in "
        "the table (and not already deleted) but absent from the load is deleted - flagged with "
        "`soft_delete_column` (reason `missing_from_snapshot`), or removed when that is not set. A "
        "deleted key that appears again is restored (flag set back to false).",
    )
    max_delete_ratio: float = Field(
        default=0.2,
        gt=0,
        le=1,
        description="Safety stop: when a load would delete more than this share of the current "
        "records, the run FAILS and deletes nothing. An empty or truncated file must never wipe a "
        "table. Raise it only for a source that really does shrink that much.",
    )
    scope: List[str] = Field(
        default_factory=list,
        description="Columns a load covers when each file holds only part of the table (e.g. one "
        "`country` per file): only records whose scope values appear in the load are reconciled. "
        "Empty: the load covers the whole table.",
    )


class DatabaseWrite(BaseModel):
    """How ``format: database`` writes a batch. Every key is optional."""

    model_config = ConfigDict(extra="forbid")

    on_conflict: Optional[Literal["error", "ignore"]] = Field(
        default=None,
        description="Append only: on a duplicate key, `error` (default) or `ignore` (needs primary_key).",
    )
    only_changed: Optional[bool] = Field(
        default=None,
        description="Merge: leave rows whose values have not changed untouched (default true).",
    )
    batch_size: Optional[int] = Field(
        default=None, ge=1, description="Rows per bulk-load chunk (default 100000)."
    )
    create_table: Optional[bool] = Field(
        default=None,
        description="Create the table from the data when it is missing (default true).",
    )
    allow_empty_overwrite: Optional[bool] = Field(
        default=None,
        description="Overwrite with 0 rows empties the table only when true (default false).",
    )


class Materialization(BaseModel):
    """Materialization settings for writing outputs."""

    model_config = ConfigDict(extra="allow")
    strategy: str = "append"
    partition_by: List[str] = Field(default_factory=list)
    cluster_by: List[str] = Field(default_factory=list)
    reprocess_policy: str = "overwrite_partition"
    reprocess_date_column: Optional[str] = None
    target_path: Optional[str] = None
    format: Optional[str] = None
    location: Optional[str] = None
    scd2: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Slowly-changing-dimension (type 2) settings, used when "
            "`strategy: scd2`. All keys are optional; each has a runtime default. "
            "Known keys: surrogate_key, surrogate_key_strategy, "
            "effective_from_field, effective_to_field, current_flag_field, "
            "version_column, change_reason_column, track_columns, "
            "timestamp_field / change_date_field (aliases), "
            "end_date_default / effective_to_default (aliases), "
            "start_date_default / effective_from_default (aliases), "
            "default_effective_from, merge_dedup_guard, and unknown_member "
            "(nested: enabled, surrogate_key_value, default_values). "
            "The strict OLC v1 path rejects any other key: omitting "
            "`track_columns` means 'treat every incoming row as a change', so a "
            "misspelling of it silently produces unbounded version history."
        ),
    )
    scd1: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Type-1 dimension surrogate key, used with `strategy: merge`. The table keeps "
            "one row per `primary_key`, overwritten in place; this block adds the key facts "
            "point at. Known keys: surrogate_key (the column written, placed first), "
            "surrogate_key_strategy (`hash` — sha256 of the primary-key values joined with "
            "'|', first 16 hex chars, stable across runs — or `uuid`, new every run; "
            "default `hash`), and unknown_member (nested: enabled, surrogate_key_value, "
            "default_values; falls back to `materialization.unknown_member`). The key is "
            "a hash of `primary_key`. The strict OLC v1 path rejects any other key."
        ),
    )
    fact: Optional[FactConfig] = None
    soft_delete_column: Optional[str] = Field(
        default=None,
        description="With `strategy: merge`: the column set to `soft_delete_value` when a record is "
        "deleted - by a source delete signal (`source.cdc_op_field` / `cdc_delete_values`) or by "
        "`deletion: {strategy: snapshot_reconcile}`. Omit it and deleted records are REMOVED (hard delete).",
    )
    soft_delete_value: Any = True
    soft_delete_time_column: Optional[str] = Field(
        default=None, description="Column stamped with when the record was deleted."
    )
    soft_delete_reason_column: Optional[str] = Field(
        default=None,
        description="Column recording why: `cdc_delete_signal` or `missing_from_snapshot`.",
    )
    deletion: Optional["DeletionConfig"] = Field(
        default=None,
        description="How deletes are DETECTED when the source never says so. Use "
        "`{strategy: snapshot_reconcile}` when every load is a FULL file of the current records (a "
        "daily full extract, e.g. over SFTP): a key in the table but missing from the load is "
        "deleted. Needs `strategy: merge` and `primary_key`. Never use it on an incremental feed - "
        "every record not in that batch would be deleted.",
    )
    table_properties: Optional[Dict[str, str]] = None
    compaction: Optional[Dict[str, Any]] = None
    unknown_member: Optional[Dict[str, Any]] = None
    merge_dedup_guard: Optional[bool] = False
    # Declared, not merely tolerated. `_MAT_KNOWN_KEYS` below already listed these — the
    # lenient runtime accepted them — but the canonical strict path walks DECLARED FIELDS,
    # so a contract using the runtime's own dual-write feature was rejected by the
    # standard that is supposed to describe it.
    secondary_targets: Optional[List[SecondaryTarget]] = None
    dlt_destination: Optional[str] = None
    dlt_credentials: Optional[Any] = None
    dlt_dataset_name: Optional[str] = None
    # format: database - the runtime's native writer (2026-11-18): a bulk load and one upsert
    # statement per batch, in one transaction. `format: dlt` is unchanged.
    connection: Optional[str] = Field(
        default=None,
        description="With `format: database`: a secret reference to the connection URL (`env:PG_URL`).",
    )
    table: Optional[str] = Field(
        default=None, description="With `format: database`: the target `schema.table`."
    )
    write: Optional[DatabaseWrite] = None
    _MAT_KNOWN_KEYS: set = {
        "strategy",
        "partition_by",
        "cluster_by",
        "reprocess_policy",
        "reprocess_date_column",
        "target_path",
        "format",
        "location",
        "scd2",
        "scd1",
        "fact",
        "soft_delete_column",
        "soft_delete_value",
        "soft_delete_time_column",
        "soft_delete_reason_column",
        "deletion",
        "table_properties",
        "compaction",
        "unknown_member",
        "merge_dedup_guard",
        "secondary_targets",
        "dlt_destination",
        "dlt_credentials",
        "dlt_dataset_name",
        "connection",
        "table",
        "write",
    }

    @model_validator(mode="after")
    def _database_format_is_complete(self) -> "Materialization":
        if str(self.format or "").lower() == "database":
            missing = [k for k in ("connection", "table") if not getattr(self, k)]
            if missing:
                raise ValueError(
                    f"materialization.format: database needs {' and '.join(missing)}"
                )
            if str(self.strategy or "").lower() == "scd2":
                raise ValueError(
                    "materialization.format: database does not support strategy scd2 yet; "
                    "use format: dlt for SCD2"
                )
        return self

    @model_validator(mode="after")
    def _deletion_needs_merge(self) -> "Materialization":
        # A snapshot is reconciled against the records a MERGE keeps; append and overwrite keep
        # no current set to compare it with, so the setting would silently do nothing.
        if self.deletion is not None and str(self.strategy).lower() != "merge":
            raise ValueError("materialization.deletion needs strategy: merge")
        return self


class UpstreamContractRef(BaseModel):
    """A structured reference to an upstream contract this one depends on.

    Richer sibling of the plain ``upstream: List[str]`` — carries the upstream
    contract's mesh coordinates (layer / domain / system) for end-to-end lineage.
    """

    model_config = ConfigDict(extra="allow")
    contract: str
    layer: Optional[str] = None
    domain: Optional[str] = None
    system: Optional[str] = None
    note: Optional[str] = None


class UpstreamSource(BaseModel):
    """An upstream *origin* of a contract's data that is **not** itself an OLC contract —
    a source system, a landing zone, an external file / API / database / stream, etc.

    This is the upstream mirror of :class:`DownstreamConsumer`: where downstream captures
    consumers with no contract of their own (a BI report reading through a semantic model),
    ``upstream_sources`` captures producers with no contract of their own. It records the
    ingestion provenance the mesh cannot otherwise express — most commonly the
    ``source system → landing zone → bronze`` chain, since neither the source nor the
    landing zone has an OLC file.

    Self-referential: each hop may declare its own ``upstream_sources``, so a bronze
    contract can nest ``landing ← source_system`` end to end. The strict OLC v1 path
    recurses into these and enforces the same key rules.

    Example YAML::

        upstream_sources:
          - type: landing                       # the direct producer of this contract
            name: GA4 app_events landing
            path: "{landing_root}/app_events"
            format: json
            upstream_sources:
              - type: source_system             # where the landing data came from
                name: Google Analytics 4
                system: Google LLC
    """

    model_config = ConfigDict(extra="allow")
    type: str
    name: str
    system: Optional[str] = None  # owning system / vendor (e.g. "Google LLC")
    path: Optional[str] = None  # landing path / source URI
    format: Optional[str] = None
    catalog_path: Optional[str] = None
    owner: Optional[str] = None
    description: Optional[str] = None
    note: Optional[str] = None
    columns_used: List[str] = Field(default_factory=list)
    # Nested origins that feed THIS source (e.g. the source system behind a landing zone).
    upstream_sources: List[UpstreamSource] = Field(default_factory=list)


# Resolve the self-referential ``upstream_sources`` forward ref above.
UpstreamSource.model_rebuild()


class DownstreamConsumer(BaseModel):
    """
    A downstream consumer of a contract's output.

    Enables end-to-end lineage tracking from source → gold → dashboard/report.
    Declared on gold-layer contracts to capture what uses the data.

    Example YAML:
        downstream:
          - type: dashboard
            name: Monthly Revenue Dashboard
            platform: power_bi
            url: https://app.powerbi.com/groups/.../dashboards/...
            owner: analytics-team
            refresh: "daily 06:00 UTC"

          - type: report
            name: Weekly Sales Report
            platform: databricks_sql

          - type: api
            name: Customer Lookup API
            platform: internal
            url: https://api.internal.com/v1/customers

          - type: ml_model
            name: Churn Prediction
            platform: mlflow
            owner: data-science

          - type: feed                  # data sent OUTSIDE the platform
            name: Driver payouts to Sage
            destination: sage           # target system (a system slug when it is one of ours)
            format: csv
            delivery: sftp              # sftp | api | file_share | database | email | other
            path: /outbound/payouts/
            refresh: "daily 02:00 UTC"

    A ``feed`` is declared, never observed: nothing scans data leaving the platform, so a
    feed is exactly as complete as its contract says (2026-11-26).
    """

    model_config = ConfigDict(extra="allow")
    type: str
    name: str
    platform: Optional[str] = None
    url: Optional[str] = None
    owner: Optional[str] = None
    description: Optional[str] = None
    refresh: Optional[str] = None
    #: ``type: feed`` — the system the data is sent to. A ``_system.yaml`` slug when the
    #: destination is a declared system, so the estate can show a system that both sends
    #: and receives data; otherwise free text.
    destination: Optional[str] = None
    #: ``type: feed`` — the file or payload format sent (csv, json, parquet, xml, excel, …).
    format: Optional[str] = None
    #: ``type: feed`` — how it is sent: sftp, api, file_share, database, email or other.
    delivery: Optional[str] = None
    #: ``type: feed`` — where it is written (an outbound folder, endpoint or table).
    path: Optional[str] = None
    columns_used: List[str] = Field(default_factory=list)
    sla: Optional[str] = None
    managed: Optional[bool] = None
    # Nested consumers that read THROUGH this consumer, capturing multi-hop
    # lineage (e.g. gold table → semantic_model → report). A report nested under
    # a semantic_model consumes the table via that model. Self-referential; the
    # strict OLC v1 path recurses into these and enforces the same key rules.
    consumers: List[DownstreamConsumer] = Field(default_factory=list)


# Resolve the self-referential ``consumers`` forward ref above.
DownstreamConsumer.model_rebuild()


class ConfidenceConfig(BaseModel):
    """
    Configuration for HOW extraction confidence is scored.

    The confidence THRESHOLD belongs in quality.row_rules, not here::

        quality:
          row_rules:
            - name: confidence_gate
              sql: "_lakelogic_extraction_confidence >= 0.7"
              action: quarantine

    Methods:
      - log_probs: use token-level log probabilities (OpenAI, etc.)
      - self_assessment: ask the LLM to rate its own confidence
      - consistency: run extraction N times, measure field-level agreement
      - field_completeness: % of non-nullable fields that are present
    """

    enabled: bool = True
    method: str = "field_completeness"
    column: str = "_lakelogic_extraction_confidence"
    consistency_runs: int = 3


class RetryConfig(BaseModel):
    """Retry configuration for LLM API calls."""

    max_attempts: int = 3
    backoff: str = "exponential"
    initial_delay: float = 1.0


class PreprocessingConfig(BaseModel):
    """
    Preprocessing pipeline for raw unstructured files before LLM extraction.

    Bronze holds raw files (PDFs, images, videos, audio). Before the LLM
    can extract structured data, we need to convert them to text.

    Example YAML:
        preprocessing:
          content_type: pdf
          ocr:
            enabled: true
            engine: tesseract     # tesseract | azure_di | textract | google_vision
            language: eng
          chunking:
            strategy: page        # page | paragraph | sentence | fixed_size
            max_chunk_tokens: 4000
            overlap_tokens: 200

    For video:
        preprocessing:
          content_type: video
          transcription:
            engine: whisper       # whisper | azure_speech | google_speech
            language: en
          frame_extraction:
            enabled: true
            interval_seconds: 30
            engine: gpt-4o        # vision model for frame analysis
    """

    model_config = ConfigDict(extra="allow")
    content_type: str
    ocr: Optional[Dict[str, Any]] = None
    transcription: Optional[Dict[str, Any]] = None
    frame_extraction: Optional[Dict[str, Any]] = None
    chunking: Optional[Dict[str, Any]] = None
    file_column: Optional[str] = None
    text_output_column: str = "_extracted_text"


class LineItemsConfig(BaseModel):
    """One row per ITEM of a document (an invoice's lines) instead of one row per document."""

    model_config = ConfigDict(extra="forbid")
    fields: List[str] = Field(
        ...,
        min_length=1,
        description="The output fields read once per item. Every other output field is read once "
        "per document and repeated on each of its rows.",
    )
    number_column: str = Field(
        "item_number",
        description="Integer column holding the item's position in its document (1, 2, 3...). With "
        "the document's path it identifies a row. Declare it in `model.fields`.",
    )


class EscalateConfig(BaseModel):
    """The model that reads a document LakeLogic's own reader read badly.

    LakeLogic reads every document first (OCR and patterns: no model, no cost). Only a document
    read below ``below_confidence`` goes to the model; the better reading is kept, and
    ``_lakelogic_extraction_attempts`` records both::

        extraction:
          provider: document
          escalate:
            provider: xai
            model: grok-4.5
            below_confidence: 0.9

    What is still below the bar is decided by a quality rule, as for any extraction."""

    model_config = ConfigDict(extra="allow")
    provider: str = Field(
        ..., description="A model provider (openai, anthropic, xai, ...)."
    )
    model: str = Field(..., min_length=1, description="The model, named: never `auto`.")
    below_confidence: float = Field(
        0.9,
        gt=0,
        le=1,
        description="The share of the contract's fields LakeLogic must find. Below it, the model reads the document.",
    )
    send: Literal["auto", "text", "picture"] = Field(
        "auto",
        description="`auto`: the picture of a scan or photo when the provider's models read "
        "pictures, the text of anything else. `text`: OCR text only. `picture`: always the picture.",
    )


class ExtractionConfig(BaseModel):
    """
    LLM extraction configuration for unstructured data processing.

    Turns raw unstructured content (text, PDFs, images, audio, video)
    into structured rows via LLM, governed by the data contract.

    Example YAML:
        extraction:
          provider: openai
          model: gpt-4o-mini
          temperature: 0.1
          prompt_template: |
            Extract the following from this support ticket:
            {{ ticket_body }}
          output_schema:
            - name: sentiment
              type: string
              enum: [positive, neutral, negative]
          source:
            text_column: ticket_body
          confidence:
            min_threshold: 0.8
    """

    model_config = ConfigDict(extra="allow")
    provider: str = Field(
        ...,
        description="Who extracts. `document`: offline, no LLM - reads each PDF, scan, image or "
        "Word file (source.format pdf | image | docx) into one row, each field filled by its regex "
        "(see `patterns` / field `extraction_examples`); needs LakeLogic Core 1.82+ with "
        "`lakelogic[documents]`. `regex`: the same over a text column. Otherwise an LLM provider "
        "(`openai`, `anthropic`, ...) for values that are not labelled or must be inferred.",
    )
    model: str = "auto"
    temperature: float = 0.1
    max_tokens: int = 1000
    response_format: str = "json"
    prompt_template: Optional[str] = None
    system_prompt: Optional[str] = None
    text_column: Optional[str] = None
    context_columns: List[str] = Field(default_factory=list)
    line_items: Optional[LineItemsConfig] = Field(
        None,
        description="One row per item instead of one per document. Needs a model provider: the "
        "pattern readers find one value per field. A document with no items keeps one row with "
        "its item fields empty.",
    )
    send: Literal["auto", "text", "picture"] = Field(
        "text",
        description="What a model provider is given. `text`: the document's text (OCR for a scan). "
        "`auto`: the picture of a scan or photo when the provider's models read pictures, the text "
        "of anything else. `picture`: always the picture.",
    )
    date_order: Optional[Literal["day_first", "month_first"]] = Field(
        None,
        description="Which way round the documents print a date such as 02/11/2026. Without it such a "
        "date is left as printed and fails a `date` field's type; a month written as a word, and a "
        "day above 12, need no order.",
    )
    escalate: Optional[EscalateConfig] = Field(
        None,
        description="With `provider: document`: the model that reads only the documents "
        "LakeLogic's own reader read badly.",
    )
    preprocessing: Optional[PreprocessingConfig] = None
    output_schema: List[FieldDefinition] = Field(default_factory=list)
    # provider: regex — deterministic, offline extraction. Maps each output field
    # to a regex with one capture group applied to the text_column. No LLM/network;
    # makes the extraction path testable and conformance-checkable across engines.
    # provider: document — the same patterns over each FILE's text (PDF, scan, image, Word),
    # read offline; a field's first `extraction_examples` entry is its pattern when absent here.
    patterns: Optional[Dict[str, str]] = Field(
        None,
        description="field -> regex with ONE capture group, for `provider: document` / `regex`. "
        "Wins over a field's `extraction_examples`.",
    )
    batch_size: int = 50
    concurrency: int = 5
    retry: Optional[RetryConfig] = Field(default_factory=RetryConfig)
    confidence: Optional[ConfidenceConfig] = Field(default_factory=ConfidenceConfig)
    max_cost_per_run: Optional[float] = None
    max_rows_per_run: Optional[int] = None
    fallback_model: Optional[str] = None
    fallback_provider: Optional[str] = None
    redact_pii_before_llm: bool = False
    pii_fields: List[str] = Field(default_factory=list)


class LineageConfig(BaseModel):
    """Lineage capture settings."""

    model_config = ConfigDict(extra="allow")
    enabled: bool = False
    capture_source_path: bool = True
    capture_timestamp: bool = True
    capture_run_id: bool = True
    source_column_name: str = "_lakelogic_source"
    timestamp_column_name: str = "_lakelogic_processed_at"
    run_id_column_name: str = "_lakelogic_run_id"
    capture_contract_name: bool = True
    contract_name_column_name: str = "_lakelogic_contract_name"
    capture_domain: bool = True
    capture_system: bool = True
    domain_column_name: str = "_lakelogic_domain"
    system_column_name: str = "_lakelogic_system"
    capture_created_at: bool = True
    created_at_column_name: str = "_lakelogic_created_at"
    capture_created_by: bool = True
    created_by_column_name: str = "_lakelogic_created_by"
    created_by_override: Optional[str] = None
    preserve_upstream: List[str] = Field(default_factory=list)
    upstream_prefix: str = "_upstream"
    run_id_source: str = "run_id"
    _LINEAGE_KNOWN_KEYS: set = {
        "enabled",
        "capture_source_path",
        "capture_timestamp",
        "capture_run_id",
        "source_column_name",
        "timestamp_column_name",
        "run_id_column_name",
        "capture_contract_name",
        "contract_name_column_name",
        "capture_domain",
        "capture_system",
        "domain_column_name",
        "system_column_name",
        "capture_created_at",
        "created_at_column_name",
        "capture_created_by",
        "created_by_column_name",
        "created_by_override",
        "preserve_upstream",
        "upstream_prefix",
        "run_id_source",
    }


class ExternalLogic(BaseModel):
    """External logic hook for advanced processing.

    ``engine`` is REQUIRED: external logic operates on an engine-specific
    DataFrame, so the engine it runs against must be declared explicitly
    (polars | spark | duckdb | ...) rather than left to an implicit default.
    """

    type: str
    path: str
    engine: str  # required — engine the external logic runs against
    entrypoint: str = "run"
    args: Dict[str, Any] = Field(default_factory=dict)
    output_path: Optional[str] = None
    output_format: Optional[str] = None
    handles_output: Optional[bool] = None
    kernel_name: Optional[str] = None
