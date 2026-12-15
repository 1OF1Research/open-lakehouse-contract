"""Registry documents — ``_domain.yaml`` and ``_system.yaml`` as validatable models.

A contract describes ONE dataset. The two registry files describe the estate the
contracts live in: who owns it, what it costs, how long data is kept, who gets told when
something breaks, what the layers are called, and which contracts belong to which system.
``OLCContractV1`` never modelled them, so until now the only check either file got was
``yaml.safe_load`` — "is this parseable" reported to the user as "valid". A misspelled
``on_events`` token, a channel that routes nowhere, a ``run_log_backend`` typo: all passed.

**Additive by construction.** These are NEW documents. ``OLCContractV1`` is unchanged, so
every existing consumer of the published standard is unaffected.

**Reuse over redefinition.** Where the contract already models a block correctly, these
documents use the same nested type — ``Notification``, ``LineageConfig``,
``Materialization``, ``SchemaPolicy``, ``StrictServer``. A second copy of ``Notification``
here would be exactly the drift these models exist to prevent: two definitions of one
concept, free to disagree. Blocks the contract leaves as ``Dict[str, Any]``
(``compliance``, ``observatory``, ``metadata``) are modelled properly here, because an
untyped bag is where the typos hide.

**Layer maps.** A contract has one ``server`` and one ``materialization``; a system
declares them per layer (``bronze`` / ``silver`` / ``gold``). So those fields are
``Dict[str, <the contract's type>]`` — same value shape, keyed by layer name.

**Lenient parse, strict check** — the contract's own arrangement. The models allow extra
keys (``x-`` vendor blocks are legitimate), and :func:`olc.models.collect_unknown_nested_keys`
overlays the unknown-key report. Validating shape and reporting unknown keys are different
questions and stay separate.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from olc.models._nested import (
    DatabaseWrite,  # noqa: F401 - resolves Materialization.write on registry subclasses
    LineageConfig,
    Materialization,
    Notification,
    PostIngestionConfig,
    Quarantine,
    SchemaPolicy,
)
from olc.models._strict_keys import collect_unknown_nested_keys

__all__ = [
    "CANONICAL_NOTIFICATION_EVENTS",
    "DEPRECATED_NOTIFICATION_EVENTS",
    "NOTIFICATION_EVENTS",
    "NOTIFICATION_EVENT_TOKENS",
    "PRODUCT_ID_PATTERN",
    "ActiveGates",
    "BusinessConcept",
    "BusinessRelationship",
    "BusinessStory",
    "Cardinality",
    "StoryStep",
    "StoryStepKind",
    "AccountableFor",
    "DPOReview",
    "DataProductEntry",
    "DomainCompliance",
    "DomainCost",
    "DomainObservatory",
    "DomainOwnership",
    "DomainRetention",
    "DomainSLO",
    "ExpectedOutputEntry",
    "ExternalSource",
    "LayerPostIngestion",
    "LayerServer",
    "OLCDomainV1",
    "OLCSystemV1",
    "OwnershipContact",
    "OwnershipParty",
    "RegistryEnvironment",
    "RegistryNotification",
    "RegistryQuarantine",
    "SourceSystem",
    "SourceSystemFormat",
    "SourceSystemKind",
    "SystemContractEntry",
    "SystemCost",
    "SystemMetadata",
    "SystemStorage",
    "canonical_event",
    "load_strict_domain",
    "load_strict_system",
    "preferred_spelling",
]


class _Base(BaseModel):
    """Allow extra keys, exactly as the contract's nested models do.

    Vendor blocks (``x-azure-storage``) and forward-compatible additions must not make a
    valid file invalid. Unknown keys are *reported* by the strict overlay rather than
    rejected here.
    """

    model_config = ConfigDict(extra="allow", populate_by_name=True)


# ── Ownership ─────────────────────────────────────────────────────────────────


class OwnershipContact(_Base):
    """One named human, with the role that says when to wake them."""

    name: Optional[str] = None
    role: Optional[str] = None
    email: Optional[str] = None
    slack: Optional[str] = None


#: What an owner answers for: the kind of judgement a question needs.
AccountableFor = Literal[
    "blocking_questions",
    "business_semantics",
    "pii_signoff",
    "cost",
    "source_authority",
    "operational",
]


class OwnershipParty(_Base):
    """One accountable person or group, and what they answer for.

    ``name`` is for reading; ``user`` / ``group`` are stable ids a runtime can resolve. A
    party needs at least one of the three: an owner nobody can name is not an owner.
    """

    name: Optional[str] = None
    user: Optional[str] = None
    group: Optional[str] = None
    accountable_for: Optional[Union[AccountableFor, List[AccountableFor]]] = None
    notify: Optional[Union[str, List[str]]] = None
    may_waive_questions: Optional[bool] = None
    escalation_policy: Optional[str] = None

    @model_validator(mode="after")
    def _someone_is_named(self) -> "OwnershipParty":
        if not any((v or "").strip() for v in (self.name, self.user, self.group)):
            raise ValueError("needs at least one of name, user or group")
        return self


class DomainOwnership(_Base):
    """Who answers for this domain.

    The contract has flat ``info.owner`` / ``info.contact`` strings. A domain needs the
    structure: a team, an escalation list with roles, and the accounting handles
    (``cost_center``, ``jira_project``) that neither belongs on a single dataset nor
    survives being flattened into one string.

    The four roles are the people; ``domain_owner`` / ``team`` stay the accountable group
    and the fallback when a role is not declared.
    """

    business_owner: Optional[OwnershipParty] = None
    data_steward: Optional[OwnershipParty] = None
    technical_owner: Optional[OwnershipParty] = None
    support: Optional[OwnershipParty] = None
    domain_owner: Optional[str] = None
    team: Optional[str] = None
    contacts: List[OwnershipContact] = Field(default_factory=list)
    cost_center: Optional[str] = None
    jira_project: Optional[str] = None


# ── Service levels ────────────────────────────────────────────────────────────


class SLOFreshness(_Base):
    max_delay_minutes: Optional[float] = None
    check_column: Optional[str] = None
    max_source_delay_minutes: Optional[float] = None
    source_check_columns: Optional[List[str]] = None
    source_check_column: Optional[str] = None
    warn_only: Optional[bool] = None


class SLORowCount(_Base):
    min_rows: Optional[int] = None
    max_rows: Optional[int] = None
    anomaly_multiplier: Optional[float] = None
    warn_only: Optional[bool] = None


class SLOQualitySeverity(_Base):
    min_good_ratio: Optional[float] = None
    max_quarantine_ratio: Optional[float] = None


class SLOQuality(_Base):
    """Thresholds — NOT the contract's ``quality`` block.

    The contract's ``quality`` is a rule set (``row_rules`` / ``dataset_rules``). This is
    a pass mark on the outcome of those rules. Same word, two meanings, deliberately kept
    apart: modelling them with one type would let a rule list be accepted where a
    threshold belongs.
    """

    min_good_ratio: Optional[float] = None
    max_quarantine_ratio: Optional[float] = None
    by_severity: Dict[str, SLOQualitySeverity] = Field(default_factory=dict)


class SLOSchedule(_Base):
    expected_start: Optional[str] = None
    expected_end: Optional[str] = None
    timezone: Optional[str] = None
    grace_minutes: Optional[float] = None
    days: Optional[List[str]] = None
    warn_only: Optional[bool] = None


class DomainSLO(_Base):
    """Per-layer or flat service levels for the domain.

    Deliberately NOT the contract's ``ServiceLevel``: that one is
    ``freshness / availability / row_count / completeness``, while a domain declares
    ``freshness / row_count / quality / schedule``. The two overlap on half their fields
    and differ on the other half, so sharing a type would silently accept a field the
    consumer of the other never reads.

    Values may be a layer map (``freshness: {bronze: {...}}``) or a flat block, because
    both forms exist in the wild; the union keeps the file valid either way.
    """

    freshness: Optional[Union[SLOFreshness, Dict[str, SLOFreshness]]] = None
    row_count: Optional[Union[SLORowCount, Dict[str, SLORowCount]]] = None
    quality: Optional[SLOQuality] = None
    schedule: Optional[Union[SLOSchedule, Dict[str, SLOSchedule]]] = None
    availability: Optional[Dict[str, Any]] = None
    completeness: Optional[Dict[str, Any]] = None


# ── Cost ──────────────────────────────────────────────────────────────────────


class CostBudget(_Base):
    daily_limit: Optional[float] = None
    weekly_limit: Optional[float] = None
    monthly_limit: Optional[float] = None
    per_run_anomaly_multiplier: Optional[float] = None
    alert_channels: Optional[List[str]] = None


class CostCluster(_Base):
    min_nodes: Optional[int] = None
    max_nodes: Optional[int] = None
    scaling_assumption: Optional[str] = None


class CostRates(_Base):
    dbu_per_hour: Optional[float] = None
    storage_per_gb_month: Optional[float] = None
    vcpu_hour: Optional[float] = None
    cluster: Optional[CostCluster] = None


class DomainCost(_Base):
    """What the domain is allowed to spend. A budget, not a rate card."""

    currency: Optional[str] = None
    budget: Optional[CostBudget] = None


class SystemCost(_Base):
    """What the system's compute costs. A rate card, not a budget.

    Kept separate from :class:`DomainCost` because they answer different questions and
    share only ``currency``. One type covering both would accept ``budget`` on a rate
    card and ``dbu_per_hour`` on a spending limit.
    """

    currency: Optional[str] = None
    provider: Optional[str] = None
    attribution: Optional[str] = None
    rates: Optional[CostRates] = None
    cluster: Optional[CostCluster] = None
    layer_rates: Dict[str, CostRates] = Field(default_factory=dict)
    budget: Optional[CostBudget] = None


# ── Compliance / retention / observatory ──────────────────────────────────────


class ComplianceFramework(_Base):
    """One regulation's applicability to this domain.

    Written as a MAP (``frameworks: {gdpr: {...}, hipaa: {...}}``), not a list of names:
    a domain has to record that a framework was considered and found not to apply, and a
    list can only say which ones do. "Not applicable, decided" and "never assessed" are
    different states, and the gate reads them differently.
    """

    applicable: Optional[bool] = None
    jurisdiction: Optional[str] = None
    legal_basis: Optional[str] = None
    special_category_data: Optional[bool] = None
    dpia_required: Optional[bool] = None
    dpo_review: Optional[DPOReview] = None
    notes: Optional[str] = None


class DPOReview(_Base):
    """A data protection officer's review: whether one is needed, and how it ended."""

    required: Optional[bool] = None
    reason: Optional[str] = None
    ticket: Optional[str] = None
    reviewed_by: Optional[str] = None
    #: YAML reads an unquoted ``2026-12-07`` as a date, so both are accepted.
    reviewed_on: Optional[Union[date, str]] = None
    #: When the review is, or was, due. ``next_review`` is the one after it.
    review_date: Optional[Union[date, str]] = None
    next_review: Optional[Union[date, str]] = None
    outcome: Optional[str] = None


class ComplianceProcessor(_Base):
    """A third party the data reaches, and the instrument that permits it."""

    name: Optional[str] = None
    role: Optional[str] = None
    country: Optional[str] = None
    agreement: Optional[str] = None
    mechanism: Optional[str] = None


class ComplianceErasure(_Base):
    strategy: Optional[str] = None
    emit_with_pipeline_metadata: Optional[bool] = None
    subject_id_column: Optional[str] = None


class DomainCompliance(_Base):
    """Modelled, where the contract keeps ``compliance`` as an opaque dict.

    This block drives real gates (residency, DPO review, framework coverage), so a
    misspelled key here fails silently in exactly the place where silence is least
    acceptable.
    """

    sensitivity: Optional[str] = None
    purpose: Optional[Union[str, List[str]]] = None
    risk_level: Optional[str] = None
    risk_triggers: Optional[List[str]] = None
    dpo_review_required: Optional[bool] = None
    #: The sign-off itself, for the whole domain. ``dpo_review`` says who and when.
    dpo_reviewed: Optional[bool] = None
    dpo_review: Optional[DPOReview] = None
    frameworks: Optional[Union[Dict[str, ComplianceFramework], List[str]]] = None
    data_residency: Optional[str] = None
    cross_border_transfer: Optional[bool] = None
    transfer_mechanism: Optional[str] = None
    shared_with: Optional[List[Union[ComplianceProcessor, str]]] = None
    erasure: Optional[ComplianceErasure] = None


class DomainRetention(_Base):
    """ISO-8601 durations per layer (``P7D``, ``P90D``, ``P7Y``), and for the source system.

    ``source`` is how long the source system should keep a record, stated by the domain owner.
    It is the limit the lakehouse copies are compared with: a copy kept longer than the source
    needs a recorded reason. An asset contract's ``compliance.retention.period`` overrides it
    for that asset.
    """

    source: Optional[str] = None
    bronze: Optional[str] = None
    silver: Optional[str] = None
    gold: Optional[str] = None

    @field_validator("source")
    @classmethod
    def _source_is_a_duration(cls, v: Optional[str]) -> Optional[str]:
        """New key, so it is checked from the start: ISO 8601 or the short form (``6y``)."""
        if v is None:
            return v
        from olc.models.compliance import RETENTION_PERIOD

        text = str(v).strip()
        if not re.match(RETENTION_PERIOD, text) or text in ("P", "PT") or text.endswith("T"):
            raise ValueError(f"retention.source {v!r} is not a duration: use e.g. P6Y or 6y")
        return text


class SilverQualityCoverage(_Base):
    """Silver: how many of a contract's model fields must carry at least one check.

    ``field_check_target`` is a fraction (``0.7`` = 70% of fields). Omitted means
    coverage is reported only — no pass/fail.
    """

    field_check_target: Optional[float] = Field(default=None, ge=0.0, le=1.0)


#: Gold dataset checks a domain can require.
#:
#: ``grain_unique`` — a uniqueness check on the model's grain (primary/natural key).
#: ``referential_integrity`` — every fact→dimension link has an orphan check.
GoldRequiredCheck = Literal["grain_unique", "referential_integrity"]


class GoldQualityCoverage(_Base):
    """Gold: which model-derived dataset checks are required. Omitted = report only."""

    require: Optional[List[GoldRequiredCheck]] = None


class QualityCoverage(_Base):
    """What "enough checks" means for this domain (or system), per layer.

    Declarative expectations a platform scores contracts against. It is not a rule
    set and runs nothing — a contract's ``quality`` block carries the rules.
    """

    silver: Optional[SilverQualityCoverage] = None
    gold: Optional[GoldQualityCoverage] = None


class DomainObservatory(_Base):
    """Telemetry push. ``Dict[str, Any]`` on the contract; typed here.

    ``include_quarantine_sample`` controls rule ATTRIBUTION — which rules failed and how
    often. It carries no source rows and never has.
    """

    enabled: Optional[bool] = None
    endpoint: Optional[str] = None
    api_key: Optional[str] = None
    emit_on: Optional[List[str]] = None
    environments: Optional[List[str]] = None
    layers: Optional[List[str]] = None
    include_quarantine_sample: Optional[bool] = None
    include_schema_snapshot: Optional[bool] = None
    expected_delivery: Optional[Dict[str, Any]] = None
    spool: Optional[Dict[str, Any]] = None


# ── Notifications ─────────────────────────────────────────────────────────────


# ── Notification events ───────────────────────────────────────────────────────

#: Canonical event names, and every spelling a consumer accepts for each.
#:
#: The vocabulary was written down three times and agreed nowhere: the routing service
#: kept an alias table, the config editor offered a chip list, and the files used a third
#: set. `failed` fires at runtime but is missing from the chips, so it renders unselected
#: and is dropped on save; `slo_recovery`, `dataset_rule_failed` and `partial` are offered
#: by the chips and matched by nothing, so choosing one produces a channel that never
#: fires. Declaring it here gives all three surfaces one list to read.
#:
#: Aliases are accepted rather than deprecated: 24 real files say `failed`, and a standard
#: that invalidates a working estate to tidy its own spelling is not stricter, it is wrong.
NOTIFICATION_EVENTS: Dict[str, frozenset] = {
    "pipeline_failure": frozenset({"pipeline_failure", "failure", "failed"}),
    "quarantine": frozenset({"quarantine", "quarantined"}),
    "schema_drift": frozenset({"schema_drift", "drift"}),
    "sla_breach": frozenset({"sla_breach", "slo_breach", "slo"}),
    "scan_failed": frozenset({"scan_failed"}),
    "scan_completed": frozenset({"scan_completed", "success"}),
    "contract_changes": frozenset({"contract_changes"}),
}

#: The ONE spelling to write in a file, per event. Everything else in
#: :data:`NOTIFICATION_EVENTS` is a deprecated synonym kept so existing files keep
#: working — accepted on read, never generated, and never offered in a picker.
#:
#: One event currently has four spellings: files say ``failed`` (24 of them), the config
#: editor's chips say ``failure``, the router's internal key is ``pipeline_failure``, and
#: ``scan_failed`` shares the first two. Four names for one idea is how a channel gets
#: configured against a token some other surface does not recognise.
#:
#: ``failure`` is canonical over the more common ``failed`` deliberately: every other
#: token is a noun (``quarantine``, ``schema_drift``, ``slo_breach``) and ``failed`` is
#: the only past participle, so it is the odd one out in any list a human reads. The
#: majority spelling is a migration, not an argument.
CANONICAL_NOTIFICATION_EVENTS: Dict[str, str] = {
    "pipeline_failure": "failure",
    "quarantine": "quarantine",
    "schema_drift": "schema_drift",
    "sla_breach": "slo_breach",
    "scan_failed": "scan_failed",
    "scan_completed": "success",
    "contract_changes": "contract_changes",
}

#: Accepted, but not what to write. Reported by tooling that wants to nudge, never an error.
DEPRECATED_NOTIFICATION_EVENTS: Dict[str, str] = {
    token: canonical
    for event, tokens in NOTIFICATION_EVENTS.items()
    for canonical in (CANONICAL_NOTIFICATION_EVENTS[event],)
    for token in tokens
    if token != canonical
}

#: Every accepted spelling, plus the two wildcards the router honours.
NOTIFICATION_EVENT_TOKENS: frozenset = frozenset(
    {token for tokens in NOTIFICATION_EVENTS.values() for token in tokens}
    | {"all", "*"}
)


def preferred_spelling(token: str) -> Optional[str]:
    """The spelling to write for ``token``, or ``None`` if it is not an event.

    ``preferred_spelling("failed") == "failure"``. Deliberately separate from
    :func:`canonical_event`, which answers the different question of which internal event
    a token routes to — conflating "what should I write" with "what does this mean" is
    how four spellings appeared.
    """
    event = canonical_event(token)
    return CANONICAL_NOTIFICATION_EVENTS.get(event) if event else None


def canonical_event(token: str) -> Optional[str]:
    """The canonical name for an accepted spelling, or ``None`` if unknown."""
    lowered = str(token).strip().lower()
    for canonical, tokens in NOTIFICATION_EVENTS.items():
        if lowered in tokens:
            return canonical
    return None


class RegistryNotification(Notification):
    """A notification channel whose events are checked against the vocabulary.

    Subclassed rather than constraining the contract's own ``Notification``: that model is
    part of the contract standard and a contract carrying an unrecognised token would
    start failing for a registry problem.
    """

    @field_validator("on_events", mode="after")
    @classmethod
    def _events_must_be_recognised(cls, value: Any) -> Any:
        if not value:
            return value
        unknown = [
            token
            for token in value
            if str(token).strip().lower() not in NOTIFICATION_EVENT_TOKENS
        ]
        if unknown:
            raise ValueError(
                f"unrecognised event(s) {', '.join(sorted(unknown))} — a channel only "
                f"fires on: {', '.join(sorted(NOTIFICATION_EVENT_TOKENS))}"
            )
        return value


class NotificationsBlock(_Base):
    """The object form: a switch beside the routes it switches.

    ``notifications`` has been a bare list of channels while the kill switch lived in a
    different file under a different name (``notifications_enabled`` in ``_system.yaml``),
    which is why one reader honoured it and another did not. This form co-locates them,
    matching ``observatory``, where ``enabled`` has always sat inside the block it gates.

    The legacy list form stays valid — see :meth:`OLCDomainV1.notification_channels`.
    """

    enabled: Optional[bool] = None
    channels: List[RegistryNotification] = Field(default_factory=list)


# ── System-only blocks ────────────────────────────────────────────────────────


class RegistryEnvironment(_Base):
    """A named environment's roots.

    The contract's ``Environment`` is ``path`` + ``format`` — one dataset's location. A
    system environment carries the roots every contract in it interpolates
    (``{storage_account}``, ``{domain}``), so it is a distinct shape rather than a reuse.
    """

    storage_root: Optional[str] = None
    data_root: Optional[str] = None
    catalog: Optional[str] = None
    #: Start of a domain's own catalog name in this environment, e.g. ``rideflow_dev``.
    #: A catalog per domain is ``{domain_catalog_prefix}_{domain}``; another domain reads
    #: it as ``{domain_catalog_prefix}_marketplace``.
    domain_catalog_prefix: Optional[str] = None
    storage_account: Optional[str] = None
    quarantine_root: Optional[str] = None
    external_location_root: Optional[str] = None
    path: Optional[str] = None
    format: Optional[str] = None
    #: Where the deployed project lives on the platform: a workspace folder, a lakehouse or a
    #: repository object. Contracts reference it as ``{project_root}``.
    project_root: Optional[str] = None
    #: Where the pipeline writes its run logs, e.g. a Volume, OneLake ``Files`` folder or
    #: stage. ``{log_path}``; may itself use ``{domain}``.
    log_path: Optional[str] = None
    #: The landing-storage location, in parts: catalog, schema, volume and folder of the
    #: files a Bronze contract reads (``{ls_catalog}``, ``{ls_schema}``, ``{ls_volume}``,
    #: ``{ls_folder}``). Each may use ``{domain}``.
    ls_catalog: Optional[str] = None
    #: The landing location as one path or stage, where the platform addresses it whole
    #: (``@DB.FILES.LANDING/{system}``). ``{landing_path}``.
    landing_path: Optional[str] = None
    ls_schema: Optional[str] = None
    ls_volume: Optional[str] = None
    ls_folder: Optional[str] = None


class SystemMetadata(_Base):
    """Where the pipeline writes its own operational records.

    ``Dict[str, Any]`` on the contract, so a misspelled ``run_log_backend`` validates
    today and the run log lands nowhere.

    **A live divergence, declared rather than hidden.** Warehouse backends need a
    database and schema to qualify those tables. The Snowflake estate spells that
    ``snowflake_database`` / ``snowflake_schema``, and those names are load-bearing —
    ``lakelogic/core/quarantine.py`` and ``lakelogic/engines/snowflake.py`` read them
    directly — so the standard cannot simply rename them without breaking the engine.

    The backend-neutral ``database`` / ``schema`` are declared as the spelling every
    backend can share. Both are accepted: rejecting the Snowflake names would invalidate
    a working estate to tidy a spelling, and accepting only them would bless a
    per-vendor key in a standard meant to be vendor-neutral. The alignment is a
    follow-up in the engine (read generic first, fall back), not a schema decree.
    """

    run_log_table: Optional[str] = None
    run_log_backend: Optional[str] = None
    #: The platform these records are written on (``fabric``, ``databricks``, …). A runtime
    #: uses it where table naming differs by platform, e.g. the evidence tables beside the
    #: run log.
    platform: Optional[str] = None
    slo_checks_table: Optional[str] = None
    slo_checks_backend: Optional[str] = None
    #: The table format of those records (``delta``, ``iceberg``). SLO checks follow the run log
    #: when they name none.
    run_log_table_format: Optional[str] = None
    slo_checks_table_format: Optional[str] = None
    #: ``run_log_backend: dlt`` writes the run log to a database (Postgres, SQL Server, …);
    #: these say which one, as on a target or quarantine (2026-11-18: wherever data can be
    #: written, its run log can be written too - the runtime reads them, the schema did not).
    dlt_destination: Optional[str] = Field(
        default=None,
        description=(
            "With `run_log_backend: dlt`, the database the run log is written to: postgres, mssql, …"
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
            "The schema the run log is written in. Default: an existing `run_logs`, else the runtime default."
        ),
    )
    run_log_connection: Optional[str] = Field(
        default=None,
        description=(
            "With `run_log_backend: database`: a secret reference to the connection URL "
            "(defaults to the contract's materialization.connection)."
        ),
    )
    # Backend-neutral qualification for the tables above.
    catalog: Optional[str] = None
    database: Optional[str] = None
    schema_name: Optional[str] = Field(default=None, alias="schema")
    # The Snowflake estate's existing spelling, read by name in the engine today.
    snowflake_database: Optional[str] = None
    snowflake_schema: Optional[str] = None
    #: The Google Cloud project a BigQuery run log and quarantine are written in.
    bigquery_project: Optional[str] = None


class SystemStorage(_Base):
    """Path templates. Values interpolate ``{catalog}``, ``{domain}``, ``{system}``."""

    domain_catalog: Optional[str] = None
    #: Where a layer's tables live when each layer has its own schema, e.g.
    #: ``"`{catalog}_{domain}`.bronze"``. Set, a contract's table is
    #: ``{<layer>_root}.{table_name}``; omitted, it is ``{domain_catalog}.{table_name}``
    #: (one schema per domain, the layer in the table name). A catalog per domain is these
    #: three, plus ``domain_catalog`` naming the schema for the runtime's own tables.
    bronze_root: Optional[str] = None
    silver_root: Optional[str] = None
    gold_root: Optional[str] = None
    quarantine_root: Optional[str] = None
    #: Name template for a contract's quarantine table under ``quarantine_root``, e.g.
    #: ``quarantine_{table}`` - rejects sit beside their table in the domain schema.
    #: Interpolates ``{table}``, ``{domain}``, ``{system}``. Omitted = the runtime default.
    quarantine_table_name: Optional[str] = None
    external_location_root: Optional[str] = None
    contract_root: Optional[str] = None
    landing_root: Optional[str] = None
    log_root: Optional[str] = None
    landing_path: Optional[str] = None
    contract_path: Optional[str] = None
    archive_path: Optional[str] = None
    log_path: Optional[str] = None
    slo_checks_path: Optional[str] = None
    quarantine_path: Optional[str] = None
    bronze_path: Optional[str] = None
    silver_path: Optional[str] = None
    gold_path: Optional[str] = None


class SystemContractEntry(_Base):
    """One contract in the system's roster.

    Has no contract-side equivalent, and should not: a contract cannot list itself.
    """

    layer: Optional[str] = None
    entity: Optional[str] = None
    path: Optional[str] = None
    enabled: Optional[bool] = None
    depends_on: Optional[List[str]] = None


class ExternalSource(_Base):
    """A source outside the platform.

    Close to the contract's ``UpstreamSource`` but not the same: this adds
    ``source_domain`` and ``consumed_by`` (which contracts read it), and both are the
    reason the block exists at system level. Named ``external_sources`` in the file;
    the contract calls the adjacent idea ``upstream_sources``.
    """

    name: Optional[str] = None
    type: Optional[str] = None
    source_domain: Optional[str] = None
    catalog_path: Optional[str] = None
    path: Optional[str] = None
    format: Optional[str] = None
    owner: Optional[str] = None
    description: Optional[str] = None
    consumed_by: Optional[List[str]] = None


#: What kind of source a system is. ``other`` is the honest answer for anything else.
SourceSystemKind = Literal[
    "erp", "app_database", "saas_api", "file_drop", "stream", "other"
]
#: How a source system's data arrives.
#: Documents (pdf, docx, image) are real formats: Core extracts fields from them.
SourceSystemFormat = Literal[
    "csv",
    "json",
    "parquet",
    "avro",
    "xml",
    "excel",
    "pdf",
    "docx",
    "image",
    "table",
    "stream",
    "other",
]


class SourceSystem(_Base):
    """What a system IS — the source behind one ``_system.yaml`` (2026-11-26).

    In a LakeLogic estate one system folder is one source system, and ``system:`` (the
    slug) stays its identity. Until this block the slug was all a system recorded, so the
    estate showed ``google_analytics`` and guessed the vendor's logo from the name.

    Named ``source_system``, not ``source``: a bronze contract's ``source:`` block already
    means how to read the landing zone, and one word must not mean two things.

    Example YAML::

        system: google_analytics
        source_system:
          name: Google Analytics 4
          kind: saas_api
          vendor: Google
          formats: [json]
          connection: ga4-prod
    """

    #: Display name ("Sage 200", "Google Analytics 4").
    name: Optional[str] = None
    kind: Optional[SourceSystemKind] = None
    #: The vendor ("Sage", "Google"); free text. ``None`` for the organisation's own app.
    vendor: Optional[str] = None
    #: How its data arrives. With more than one, a contract states which it uses.
    formats: List[SourceSystemFormat] = Field(default_factory=list)
    #: Name of the platform connection that reads it.
    connection: Optional[str] = None
    #: Owner of the SOURCE, when that is not the domain owner.
    owner: Optional[str] = None
    description: Optional[str] = None


# ── Data products ─────────────────────────────────────────────────────────────

#: A product or expected-output ``id``: a lowercase slug, set once and never changed. The
#: display ``name`` is a separate field, so a rename never breaks a contract's
#: ``info.data_product`` reference.
PRODUCT_ID_PATTERN = r"^[a-z][a-z0-9_]{1,62}$"


def _duplicate_ids(entries: List[Any]) -> List[str]:
    seen: set = set()
    dupes: List[str] = []
    for entry in entries:
        entry_id = getattr(entry, "id", None)
        if entry_id in seen and entry_id not in dupes:
            dupes.append(entry_id)
        seen.add(entry_id)
    return dupes


class ExpectedOutputEntry(_Base):
    """An output a data product promises: a table, view, API or semantic model.

    Declared on the product, not derived from contracts, so an output that has been promised
    but never contracted is visible. A contract implements one by setting
    ``info.data_product_output`` to this ``id``.
    """

    id: str = Field(pattern=PRODUCT_ID_PATTERN)
    name: str
    kind: Literal["table", "view", "api", "semantic_model"] = "table"
    required: bool = True
    description: Optional[str] = None


class DataProductEntry(_Base):
    """One data product the domain is accountable for.

    A product groups contracted outputs around a shared business purpose. It is defined once,
    here; contracts reference it by ``id`` from ``info.data_product``. Shared dependencies are
    lineage, not membership: a table belongs to the product that publishes it, or to none.
    """

    id: str = Field(pattern=PRODUCT_ID_PATTERN)
    name: str
    description: Optional[str] = None
    #: Falls back to the domain's ownership when absent.
    owner: Optional[str] = None
    lifecycle: Literal["proposed", "active", "deprecated", "retired"] = "proposed"
    expected_outputs: List[ExpectedOutputEntry] = Field(default_factory=list)

    @field_validator("expected_outputs", mode="before")
    @classmethod
    def _declared_but_empty_is_empty(cls, value: Any) -> Any:
        """``expected_outputs:`` with nothing under it means none, as ``contracts:`` does."""
        return [] if value is None else value

    @field_validator("expected_outputs")
    @classmethod
    def _output_ids_are_unique(
        cls, value: List[ExpectedOutputEntry]
    ) -> List[ExpectedOutputEntry]:
        dupes = _duplicate_ids(value)
        if dupes:
            raise ValueError(
                f"expected output id declared more than once: {', '.join(dupes)}"
            )
        return value


class LayerPostIngestion(PostIngestionConfig):
    """The contract's post-ingestion settings plus the system-only retry flag.

    Subclassed rather than adding the field to ``PostIngestionConfig``: that model is
    part of the contract standard, and widening it would change what a CONTRACT accepts
    to solve a registry problem.
    """

    retry_orphaned_files: Optional[bool] = None


class LayerServer(_Base):
    """Per-layer engine settings on a system.

    NOT the contract's ``StrictServer``, which requires ``path`` — a contract names its
    own location, while a system declares behaviour for every contract in a layer and
    leaves the path to the ``storage`` templates. Reusing the contract type here made
    every real ``_system.yaml`` invalid for want of a field that does not belong in one.
    """

    type: Optional[str] = None
    path: Optional[str] = None
    format: Optional[str] = None
    mode: Optional[str] = None
    cast_to_string: Optional[bool] = None
    schema_policy: Optional[SchemaPolicy] = None
    post_ingestion: Optional[LayerPostIngestion] = None


class ActiveGates(_Base):
    """Which of the organisation's quality gates run for this domain or system.

    An allow-list, not a switch: absent or empty means inherit every org-enabled gate,
    which is the common case. Consumed by the gate evaluator, so a name that does not
    match the live gate library drops that gate — hence the legacy spellings below are
    accepted rather than silently ignored.
    """

    #: Canonical: plain gate names.
    enabled_gates: Optional[List[Any]] = None
    #: Legacy shapes the parser still accepts; the writer never emits them.
    enabled_gate_names: Optional[List[str]] = None
    disabled_gates: Optional[List[Any]] = None
    disabled_gate_names: Optional[List[str]] = None


class RegistryQuarantine(Quarantine):
    """The contract's quarantine plus ``mode``.

    Real ``_system.yaml`` files write ``mode: append`` where the contract models
    ``write_mode``. Both are accepted rather than one being declared wrong, because the
    files predate the model and rejecting them would make a working estate invalid.
    """

    mode: Optional[str] = None


# ── Business map ──────────────────────────────────────────────────────────────

#: How many of one concept relate to the other. ``unknown`` is a real answer: it is what
#: the keys say when they do not settle it, and it is never replaced by a guess.
Cardinality = Literal[
    "one_to_one", "one_to_many", "many_to_one", "many_to_many", "unknown"
]


class SharedCondition(_Base):
    """What it means for a row to be in a named state, agreed once for the domain.

    A rule in any of the domain's contracts uses it by name, ``meets('Tenancy.active')``, instead
    of copying the SQL, so a change of policy is one change.
    """

    description: Optional[str] = None
    #: One true or false test of a row of ``dataset``.
    sql: str
    #: The dataset whose columns ``sql`` reads.
    dataset: Optional[str] = None
    #: The column other datasets are matched by. Default: the concept's ``identifier``.
    key: Optional[str] = None


class BusinessConcept(_Base):
    """One business concept (Customer, Trip), defined once for the domain.

    Contracts refer to it by name (``entity: Trip``, ``identifies: Customer``) instead of
    copying the definition, so the definition cannot drift between copies.
    """

    definition: Optional[str] = None
    also_called: List[str] = Field(default_factory=list)
    not_to_be_confused_with: Optional[str] = None
    #: The column that identifies one instance, e.g. ``customer_id``.
    identifier: Optional[str] = None
    example: Optional[str] = None
    #: Named states of the concept, used in rules as ``meets('Concept.condition')``.
    conditions: Dict[str, SharedCondition] = Field(default_factory=dict)

    @field_validator("conditions", mode="before")
    @classmethod
    def _no_conditions_is_empty(cls, value: Any) -> Any:
        return {} if value is None else value

    @field_validator("also_called", mode="before")
    @classmethod
    def _declared_but_empty_is_empty(cls, value: Any) -> Any:
        return [] if value is None else value


class BusinessRelationship(_Base):
    """``Customer books Trip (one to many)`` — a relationship people agreed between two concepts."""

    from_: str = Field(alias="from")
    verb: str
    to: str
    cardinality: Cardinality = "unknown"


#: ``step`` — something the business does; ``branch`` — an alternative to the step(s) it
#: shares its ``after`` with ("or"); ``gap`` — a step the business has that no data contract
#: records yet.
StoryStepKind = Literal["step", "branch", "gap"]


class StoryStep(_Base):
    """One step of the business story, in plain words: ``Rider requests a trip``."""

    id: str
    #: Who does it — one of the story's ``actors``.
    actor: str
    text: str
    #: The business concepts the step involves, by their names in ``concepts``.
    concepts: List[str] = Field(default_factory=list)
    #: The steps that come before this one, by ``id``. Empty = the story starts here.
    after: List[str] = Field(default_factory=list)
    kind: StoryStepKind = "step"
    note: Optional[str] = None

    @field_validator("concepts", "after", mode="before")
    @classmethod
    def _declared_but_empty_is_empty(cls, value: Any) -> Any:
        return [] if value is None else value


class BusinessStory(_Base):
    """The domain's business story: who does what, in order. Merging it confirms it.

    A step names its actor from ``actors`` and its predecessors by ``id``; both are checked,
    so a story cannot point at a step or a person it does not contain.
    """

    actors: List[str] = Field(default_factory=list)
    steps: List[StoryStep] = Field(default_factory=list)

    @field_validator("actors", "steps", mode="before")
    @classmethod
    def _declared_but_empty_is_empty(cls, value: Any) -> Any:
        return [] if value is None else value

    @field_validator("steps")
    @classmethod
    def _steps_hang_together(cls, steps: List[StoryStep], info: Any) -> List[StoryStep]:
        ids = [s.id for s in steps]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ValueError(
                f"story step id declared more than once: {', '.join(dupes)}"
            )
        known = set(ids)
        for s in steps:
            missing = [a for a in s.after if a not in known]
            if missing:
                raise ValueError(
                    f"story step '{s.id}' comes after unknown step(s): {', '.join(missing)}"
                )
            if s.id in s.after:
                raise ValueError(f"story step '{s.id}' comes after itself")
        actors = (info.data or {}).get("actors") or []
        if actors:
            strangers = sorted({s.actor for s in steps if s.actor not in actors})
            if strangers:
                raise ValueError(
                    f"story step actor(s) not in actors: {', '.join(strangers)}"
                )
        return steps


# ── The documents ─────────────────────────────────────────────────────────────


class _RegistryDocument(_Base):
    """Fields shared by both registry files, because ``_system.yaml`` deep-merges over
    ``_domain.yaml`` — anything settable on a domain is overridable on a system."""

    domain: Optional[str] = None
    ownership: Optional[DomainOwnership] = None
    slo: Optional[DomainSLO] = None
    compliance: Optional[DomainCompliance] = None
    observatory: Optional[DomainObservatory] = None
    retention: Optional[DomainRetention] = None
    notifications: Optional[Union[NotificationsBlock, List[RegistryNotification]]] = (
        None
    )
    active_gates: Optional[ActiveGates] = None
    quality_coverage: Optional[QualityCoverage] = None
    bronze_layer: Optional[str] = None
    silver_layer: Optional[str] = None
    gold_layer: Optional[str] = None

    @field_validator(
        "contracts",
        "external_sources",
        "products",
        "environments",
        "materialization",
        "server",
        mode="before",
        check_fields=False,
    )
    @classmethod
    def _declared_but_empty_is_empty(cls, value: Any, info: Any) -> Any:
        """``contracts:`` with nothing under it parses as None, and means "none yet".

        Rejecting that would fail real files for writing a key they have not filled in —
        punishing the more informative form, since omitting the key entirely validates.
        A declared-but-empty block is a statement, not an error.
        """
        if value is not None:
            return value
        return (
            {}
            if info.field_name in ("environments", "materialization", "server")
            else []
        )

    def notification_channels(self) -> List[RegistryNotification]:
        """The channels, whichever form the file used.

        One reader for two shapes, so a caller never has to ask which it got — the
        question that let the list form and the boolean drift apart in the first place.
        """
        block = self.notifications
        if block is None:
            return []
        if isinstance(block, NotificationsBlock):
            return list(block.channels)
        return list(block)

    def notifications_are_enabled(self) -> bool:
        """Whether routing is on. Absent means on: a file that declares channels and no
        switch means to use them."""
        block = self.notifications
        if isinstance(block, NotificationsBlock) and block.enabled is not None:
            return bool(block.enabled)
        legacy = getattr(self, "notifications_enabled", None)
        return True if legacy is None else bool(legacy)


class OLCDomainV1(_RegistryDocument):
    """``_domain.yaml`` — a domain's ownership, service levels, budget, routing and products."""

    cost: Optional[DomainCost] = None
    #: The data products this domain defines. Domain-only: a ``_system.yaml`` does not declare or
    #: override products.
    products: List[DataProductEntry] = Field(default_factory=list)
    #: Business map: the concepts this domain defines, by name. Domain-only.
    concepts: Dict[str, BusinessConcept] = Field(default_factory=dict)
    #: Business map: agreed relationships between concepts. Domain-only.
    relationships: List[BusinessRelationship] = Field(default_factory=list)
    #: Business map: the agreed business story (actors and ordered steps). Domain-only.
    story: Optional[BusinessStory] = None

    @field_validator("concepts", "relationships", mode="before")
    @classmethod
    def _business_map_declared_but_empty(cls, value: Any, info: Any) -> Any:
        if value is not None:
            return value
        return {} if info.field_name == "concepts" else []

    @field_validator("products")
    @classmethod
    def _product_ids_are_unique(
        cls, value: List[DataProductEntry]
    ) -> List[DataProductEntry]:
        dupes = _duplicate_ids(value)
        if dupes:
            raise ValueError(
                f"data product id declared more than once: {', '.join(dupes)}"
            )
        return value


class OLCSystemV1(_RegistryDocument):
    """``_system.yaml`` — one system inside a domain: its contracts, storage and engine
    configuration, plus any domain field it overrides."""

    system: Optional[str] = None
    #: What the system is: name, kind, vendor, formats. Optional; without it the estate
    #: shows the slug and "type not declared", never a guess.
    source_system: Optional[SourceSystem] = None
    #: How contract targets are addressed: ``catalog`` (``catalog.schema.table``) or ``path``
    #: (a storage URI). Legacy ``uc`` and ``direct`` are accepted by runtimes as aliases.
    storage_mode: Optional[str] = None
    metadata: Optional[SystemMetadata] = None
    storage: Optional[SystemStorage] = None
    contracts: List[SystemContractEntry] = Field(default_factory=list)
    external_sources: List[ExternalSource] = Field(default_factory=list)
    environments: Dict[str, RegistryEnvironment] = Field(default_factory=dict)
    lineage: Optional[LineageConfig] = None
    quarantine: Optional[RegistryQuarantine] = None
    cost: Optional[SystemCost] = None
    # Per layer, unlike a contract's single value — same shape, keyed by layer name.
    materialization: Dict[str, Materialization] = Field(default_factory=dict)
    server: Dict[str, LayerServer] = Field(default_factory=dict)
    # Legacy: the kill switch that belongs inside `notifications`. Kept so existing files
    # validate; `notifications_are_enabled()` still honours it.
    notifications_enabled: Optional[bool] = None


# ── Strict loading ────────────────────────────────────────────────────────────


def _load_strict(document: Any, model_cls: type, kind: str):
    """Validate shape, then report keys the model does not declare.

    Two separate questions, deliberately answered separately — the arrangement the
    contract already uses. The models allow extra keys so a vendor block or a
    forward-compatible addition cannot make a working file invalid; this pass names
    anything undeclared so a TYPO is not silently one of them.

    Both halves are needed. Shape validation alone accepts
    ``slo.quality: {row_rules: [...]}`` — the contract's meaning of ``quality`` written
    where a domain expects thresholds — because the rule list simply rides along as an
    extra key. That is precisely the confusion this file was written to end.
    """
    if not isinstance(document, dict):
        raise ValueError(
            f"{kind} document must be a mapping, got {type(document).__name__}"
        )
    model = model_cls.model_validate(document)
    unknown = [
        key
        for key in collect_unknown_nested_keys(document, model_cls)
        # `x-` prefixed blocks are the documented vendor-extension escape hatch.
        if not key.split(".")[-1].startswith("x-")
    ]
    if unknown:
        raise ValueError(
            f"{kind} declares keys the standard does not define: {', '.join(sorted(unknown))}"
        )
    return model


def load_strict_domain(document: Any) -> OLCDomainV1:
    """Validate a ``_domain.yaml`` dict against the standard."""
    return _load_strict(document, OLCDomainV1, "_domain.yaml")


def load_strict_system(document: Any) -> OLCSystemV1:
    """Validate a ``_system.yaml`` dict against the standard."""
    return _load_strict(document, OLCSystemV1, "_system.yaml")
