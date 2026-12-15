"""Strict canonical Open Lakehouse Contract model — v1 (public source of truth).

This is the single, PUBLIC definition of what a valid OLC contract is. The JSON
Schema in ``schema/`` is generated from this model (``scripts/generate_schema.py``),
so an external contributor can regenerate the open standard with **no private
dependency**. The LakeLogic reference runtime consumes this same model.

Constraints live HERE, in Pydantic — root ``extra="forbid"``, SemVer ``version``,
required ``info``/``model``, namespaced ``extensions``, and a corrected ``server``
mode enum. Nested strictness is enforced by ``collect_unknown_nested_keys`` (the
shared nested shapes stay lenient in the runtime; here we overlay a read-only check).
"""

from __future__ import annotations

from typing import Annotated, Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from olc.models._nested import (
    DownstreamConsumer,
    Environment,
    ExternalLogic,
    ExtractionConfig,
    Info,
    LineageConfig,
    Link,
    Materialization,
    Model,
    PostIngestionConfig,
    Quality,
    Quarantine,
    SchemaPolicy,
    Profiling,
    ServiceLevel,
    SourceConfig,
    Transformation,
    UpstreamContractRef,
    UpstreamSource,
)
from olc.models._strict_keys import collect_unknown_nested_keys
from olc.models.matching import GoldenRecordConfig, MatchConfig, matching_problems
from olc.models.metrics import Metric, metric_problems

# Full SemVer 2.0.0 (major.minor.patch with optional -prerelease / +build).
_SEMVER = (
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-((?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)

# A namespaced extension key: must contain a separator (`.`, `_`, or `-`).
_EXT_KEY = r"^[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)+$"

SemVer = Annotated[str, StringConstraints(pattern=_SEMVER)]
ExtKey = Annotated[str, StringConstraints(pattern=_EXT_KEY)]


class StrictServer(BaseModel):
    """The `server` block, strict — corrected `mode` enum, no unknown keys.

    Encodes the two real modes a runtime honours (``validate`` / ``ingest``) as a
    ``Literal`` so the value set is enforced by the model, not by prose.
    """

    model_config = ConfigDict(extra="forbid")

    type: Optional[str] = None
    path: str  # Required — the target location (path / URI).
    format: str = "parquet"
    mode: Literal["validate", "ingest"] = "validate"
    cast_to_string: bool = False
    schema_policy: Optional[SchemaPolicy] = None
    post_ingestion: Optional[PostIngestionConfig] = None


class OLCContractV1(BaseModel):
    """Strict canonical OLC contract — the public standard.

    The strictness is encoded directly in the model, so the emitted JSON Schema
    is a faithful projection of it:
      * root ``extra="forbid"`` (no undeclared top-level keys),
      * ``version`` must be SemVer,
      * ``info`` and ``model`` are required,
      * vendor extras go under a namespaced ``extensions`` map,
      * ``server.mode`` is a real enum via :class:`StrictServer`.
    """

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def _reject_unknown_nested_keys(cls, data: Any) -> Any:
        """Reject nested keys the shared shapes do not declare (read-only)."""
        if isinstance(data, dict):
            unknown = collect_unknown_nested_keys(data, cls)
            if unknown:
                raise ValueError(
                    "unknown key(s) not permitted in canonical OLC contract: "
                    + ", ".join(sorted(unknown))
                )
        return data

    @model_validator(mode="after")
    def _data_product_reference_is_well_formed(self) -> OLCContractV1:
        """``info.data_product`` / ``info.data_product_output`` are product and output ids.

        Checked here, not on ``Info``: the lenient runtime re-uses ``Info``, and a format rule
        there would fail existing runtime parses. An output id without a product id names an
        output of nothing, so it is refused.
        """
        import re

        from olc.models.registry_v1 import PRODUCT_ID_PATTERN

        product = self.info.data_product
        output = self.info.data_product_output
        for label, value in (
            ("info.data_product", product),
            ("info.data_product_output", output),
        ):
            if value is not None and not re.fullmatch(PRODUCT_ID_PATTERN, value):
                raise ValueError(
                    f"{label} must be a lowercase id ({PRODUCT_ID_PATTERN}), got {value!r}"
                )
        if output is not None and product is None:
            raise ValueError("info.data_product_output requires info.data_product")
        return self

    @model_validator(mode="after")
    def _compliance_retention_is_well_formed(self) -> OLCContractV1:
        """``compliance.retention`` is the one modelled key in the open ``compliance`` map.

        ``compliance`` stays a dict (the runtime reads it by key, and contracts keep their own
        entries there); only ``retention`` is checked, because a misspelled period or key
        there would silently fall back to the domain's layer period.
        """
        if (
            isinstance(self.compliance, dict)
            and self.compliance.get("retention") is not None
        ):
            from pydantic import ValidationError

            from olc.models.compliance import ContractRetention

            try:
                ContractRetention.model_validate(self.compliance["retention"])
            except ValidationError as exc:
                problems = "; ".join(
                    f"{'.'.join(str(p) for p in e['loc']) or 'retention'}: {e['msg']}"
                    for e in exc.errors()
                )
                raise ValueError(
                    f"compliance.retention is not valid: {problems}"
                ) from None
        return self

    @model_validator(mode="after")
    def _compliance_erasure_is_well_formed(self) -> OLCContractV1:
        """``compliance.erasure`` is typed like the domain's, and its ``subject_id_column``
        must be a field of this contract: a wrong name would answer an erasure request
        with nothing, silently (2026-12-15)."""
        erasure = (
            self.compliance.get("erasure")
            if isinstance(self.compliance, dict)
            else None
        )
        if erasure is None:
            return self
        from pydantic import ValidationError

        from olc.models.compliance import ContractErasure

        try:
            parsed = ContractErasure.model_validate(erasure)
        except ValidationError as exc:
            problems = "; ".join(
                f"{'.'.join(str(p) for p in e['loc']) or 'erasure'}: {e['msg']}"
                for e in exc.errors()
            )
            raise ValueError(f"compliance.erasure is not valid: {problems}") from None
        column = parsed.subject_id_column
        columns = [column] if isinstance(column, str) else list(column or [])
        names = {f.name for f in (self.model.fields or [])} if self.model else set()
        missing = [c for c in columns if names and c not in names]
        if missing:
            raise ValueError(
                f"compliance.erasure.subject_id_column {', '.join(map(repr, missing))} "
                "is not a field of this contract"
            )
        return self

    # ── required identity ────────────────────────────────────────────────────
    version: SemVer
    info: Info
    model: Model

    # ── vendor extensions (namespaced) ───────────────────────────────────────
    extensions: Dict[ExtKey, Any] = Field(default_factory=dict)

    # ── everything else the canonical contract may carry ─────────────────────
    metadata: Dict[str, Any] = Field(default_factory=dict)
    server: Optional[StrictServer] = None
    source: Optional[SourceConfig] = None
    environments: Dict[str, Environment] = Field(default_factory=dict)
    links: List[Link] = Field(default_factory=list)
    dataset: Optional[str] = None
    primary_key: List[str] = Field(
        default_factory=list,
        description=(
            "Column(s) that identify a row. Drives merge/SCD2. A conforming runtime checks the key is "
            "unique and not null: a row with a null key column is quarantined, never written."
        ),
    )
    natural_key: List[str] = Field(
        default_factory=list,
        description=(
            "DEPRECATED. Still accepted so existing contracts validate; a conforming runtime "
            "does not read it. `primary_key` is the business key (SCD2 matches versions on it, "
            "and a type-1 surrogate key is a hash of it). State version uniqueness as a "
            "`unique` rule, e.g. `unique: {columns: [customer_id, effective_from]}`."
        ),
    )
    lineage: Optional[LineageConfig] = None
    materialization: Optional[Materialization] = None
    logic: Optional[str] = None
    external_logic: Optional[ExternalLogic] = None
    match: Optional[MatchConfig] = Field(
        None,
        description="Find the records, across tables, that are the same person, supplier or thing. "
        "Produces one row per record with its permanent id.",
    )
    golden_record: Optional[GoldenRecordConfig] = Field(
        None,
        description="One row per permanent id, each value from the most trusted system that has it. "
        "Reads the output of a `match` contract.",
    )
    observatory: Optional[Dict[str, Any]] = None
    extraction: Optional[ExtractionConfig] = None
    upstream: List[str] = Field(default_factory=list)
    upstream_contracts: List[UpstreamContractRef] = Field(default_factory=list)
    upstream_sources: List[UpstreamSource] = Field(default_factory=list)
    downstream: List[DownstreamConsumer] = Field(default_factory=list)
    schedule: Optional[str] = None
    schema_policy: Optional[SchemaPolicy] = None
    quality: Optional[Quality] = None
    transformations: List[Transformation] = Field(default_factory=list)
    service_levels: Optional[ServiceLevel] = None
    profiling: Optional[Profiling] = None
    quarantine: Optional[Quarantine] = None
    compliance: Dict[str, Any] = Field(
        default_factory=dict,
        description="Compliance settings. Open map; `retention` is modelled "
        "(ContractRetention): this contract's own retention period, overriding its domain's "
        "layer period. `erasure` is modelled (ContractErasure): `subject_id_column` names the "
        "field that identifies the data subject.",
    )
    tier: Optional[str] = None
    entity: Optional[str] = Field(
        None,
        description="Business map: the business concept this contract represents (e.g. `Payment`), "
        "by its name in the domain file's `concepts`. Optional; merging it confirms the mapping.",
    )
    contract_file_name: Optional[str] = None
    metrics: List[Metric] = Field(
        default_factory=list,
        description="Declared metrics: what this gold table's numbers mean, e.g. `Revenue = "
        "SUM(gross_revenue_amount)`. Expressions name only this contract's columns and metrics.",
    )

    @model_validator(mode="after")
    def _document_quarantine_needs_documents(self) -> "OLCContractV1":
        """``quarantine.documents`` counts documents, so it means nothing where none are read."""
        if self.quarantine and self.quarantine.documents and not self.extraction:
            raise ValueError(
                "quarantine.documents is only for a contract that reads documents: it has no `extraction`"
            )
        return self

    @model_validator(mode="after")
    def _matching_can_run(self) -> "OLCContractV1":
        """A `match` or `golden_record` block names only columns and links this contract has."""
        problems = matching_problems(self)
        if problems:
            raise ValueError("; ".join(problems))
        return self

    @model_validator(mode="after")
    def _metrics_name_only_this_contract(self) -> "OLCContractV1":
        """A metric naming a column the contract lacks, an undeclared metric, or itself, is invalid."""
        if not self.metrics:
            return self
        fields = self.model.fields
        pk = getattr(self, "primary_key", None) or []
        problems = metric_problems(
            [m.model_dump(exclude_none=True) for m in self.metrics],
            [f.name for f in fields],
            field_types={f.name: str(getattr(f, "type", "") or "") for f in fields},
            keys=[pk] if isinstance(pk, str) else list(pk),
            references=[f.name for f in fields if getattr(f, "foreign_key", None)],
        )
        if problems:
            raise ValueError("metrics: " + "; ".join(problems))
        return self
