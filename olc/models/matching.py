"""Record matching: the ``match`` and ``golden_record`` blocks.

``match`` decides WHO: which records, across tables, are the same person, supplier or thing. Its
contract produces one row per source record with the permanent id it belongs to. ``golden_record``
decides WHAT: one row per permanent id, each value taken from the most trusted system that has it.
They are two contracts because they are two tables.

A pair that is not close enough is left apart, never quarantined; a doubtful pair waits for a person.
There is no fallback between methods: they score differently, so a silent switch could join
different people.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

NAME_PATTERN = r"^[a-z][a-z0-9_]*$"

#: The columns a ``match`` contract produces beside its id column.
RECORD_SOURCE, RECORD_KEY, MATCH_RESULT = "record_source", "record_key", "match_result"
MATCH_RESULTS = ("matched", "review", "not_matched", "not_compared")


class MatchTable(BaseModel):
    """Another table whose records are matched: one of the contract's ``links``."""

    model_config = ConfigDict(extra="forbid")
    link: str = Field(description="The name of an entry in `links`.")
    key: Optional[str] = Field(
        None,
        description="The column that identifies a record here. Default: the same column as `match.key`.",
    )
    fields: Dict[str, str] = Field(
        default_factory=dict,
        description="Where this table names a column differently: `{first_name: given_name}`.",
    )


class MatchField(BaseModel):
    """One field to compare, and how."""

    model_config = ConfigDict(extra="forbid")
    field: str
    using: Literal["exact", "similar_text", "person_name", "date"] = Field(
        "exact",
        description="`exact`: same or not. `similar_text`: word order and small differences forgiven "
        "(company names). `person_name`: misspellings and initials forgiven. `date`: day and month "
        "swapped, or one digit wrong, earns part of the points.",
    )
    points: Optional[float] = Field(
        None,
        gt=0,
        le=100,
        description="`rules` only. The points of all fields add up to 100.",
    )
    ignore: List[str] = Field(
        default_factory=list,
        description="`similar_text` only. Words that say nothing, such as `ltd`.",
    )

    @model_validator(mode="after")
    def _ignore_needs_text(self) -> "MatchField":
        if self.ignore and self.using != "similar_text":
            raise ValueError(
                f"`ignore` on '{self.field}' works only with `using: similar_text`"
            )
        return self


class MatchGuard(BaseModel):
    """A pair that breaks a guard is never joined automatically, whatever it scored."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    field: str = Field(description="One of the fields in `compare`.")
    is_: Optional[Literal["different", "clearly_different"]] = Field(
        None,
        alias="is",
        description="`different`: both filled in and not the same. `clearly_different`: more than a "
        "misspelling or an initial apart.",
    )
    years_apart: Optional[int] = Field(
        None, ge=1, description="Dates this many years or more apart."
    )

    @model_validator(mode="after")
    def _one_test(self) -> "MatchGuard":
        if (self.is_ is None) == (self.years_apart is None):
            raise ValueError(
                f"guard on '{self.field}' needs exactly one of `is` or `years_apart`"
            )
        return self


class MatchConfig(BaseModel):
    """Which records are the same person or thing."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    name: str = Field(
        pattern=NAME_PATTERN, description="What is matched, such as `person`."
    )
    method: Literal["exact", "rules", "splink"] = Field(
        description="`exact`: both sides share a reliable id. `rules`: points you set. `splink`: "
        "weights learned from the data."
    )
    source_name: str = Field(
        pattern=NAME_PATTERN,
        description="The name this contract's own source is recorded under, such as "
        "`silver_resident`. Permanent: changing it makes every record of that table new.",
    )
    key: str = Field(
        description="The column that identifies a record in this contract's source."
    )
    with_: List[Union[str, MatchTable]] = Field(
        default_factory=list,
        alias="with",
        description="The other tables, by their name in `links`. Leave out to find repeats inside "
        "one table.",
    )
    on: List[str] = Field(
        default_factory=list, description="`exact` only. The shared id column(s)."
    )
    compare: List[MatchField] = Field(default_factory=list)
    only_compare_when_same: List[Union[str, List[str]]] = Field(
        default_factory=list,
        description="Two records are compared when ANY entry agrees. An entry that is a list needs "
        "all of its fields to agree.",
    )
    never_accept_when: List[MatchGuard] = Field(
        default_factory=list,
        description="Pairs that go to a person however high they score. Required when a "
        "`person_name` is compared, because relatives share a surname and an address.",
    )
    accept_at: Optional[float] = Field(
        None,
        description="Join automatically at this score. `rules`: 0 to 100. `splink`: 0 to 1.",
    )
    review_at: Optional[float] = Field(
        None, description="Ask a person from this score."
    )
    model: Optional[str] = Field(
        None,
        pattern=NAME_PATTERN,
        description="`splink` only. The approved, saved weights.",
    )
    id_column: Optional[str] = Field(
        None,
        pattern=NAME_PATTERN,
        description="The permanent id column. Default `<name>_id`.",
    )

    @property
    def id_name(self) -> str:
        return self.id_column or f"{self.name}_id"

    @property
    def tables(self) -> List[MatchTable]:
        return [MatchTable(link=t) if isinstance(t, str) else t for t in self.with_]

    @property
    def fields_used(self) -> List[str]:
        """Every field the matching reads, each once, in the order written."""
        used = [*self.on, *(c.field for c in self.compare)]
        for entry in self.only_compare_when_same:
            used += [entry] if isinstance(entry, str) else entry
        return list(dict.fromkeys(used))

    @model_validator(mode="after")
    def _fits_its_method(self) -> "MatchConfig":
        problems: List[str] = []
        scored = {
            "compare": self.compare,
            "only_compare_when_same": self.only_compare_when_same,
            "accept_at": self.accept_at,
            "review_at": self.review_at,
        }
        if self.method == "exact":
            if not self.on:
                problems.append("`method: exact` needs `on`, the shared id column(s)")
            extra = [
                k
                for k, v in {
                    **scored,
                    "never_accept_when": self.never_accept_when,
                }.items()
                if v
            ]
            if extra:
                problems.append(f"`method: exact` does not use {', '.join(extra)}")
        else:
            if self.on:
                problems.append("`on` is for `method: exact`; use `compare`")
            missing = [k for k, v in scored.items() if v is None or v == []]
            if missing:
                problems.append(f"`method: {self.method}` needs {', '.join(missing)}")
        if self.method != "splink" and self.model:
            problems.append("`model` is for `method: splink`")
        if self.method == "splink" and not self.model:
            problems.append(
                "`method: splink` needs `model`, the approved weights; a run never learns them"
            )

        top = 1 if self.method == "splink" else 100
        if (
            self.method != "exact"
            and self.accept_at is not None
            and self.review_at is not None
        ):
            if not 0 < self.review_at <= self.accept_at <= top:
                problems.append(
                    f"limits must satisfy 0 < review_at <= accept_at <= {top}, "
                    f"got review_at {self.review_at:g} and accept_at {self.accept_at:g}"
                )
        compared = [c.field for c in self.compare]
        repeated = sorted({f for f in compared if compared.count(f) > 1})
        if repeated:
            problems.append(f"compared twice: {', '.join(repeated)}")
        if self.method == "rules" and self.compare:
            unscored = [c.field for c in self.compare if c.points is None]
            if unscored:
                problems.append(
                    f"`method: rules` needs `points` on: {', '.join(unscored)}"
                )
            elif abs(sum(c.points or 0 for c in self.compare) - 100) > 1e-6:
                problems.append(
                    f"points must add up to 100, got {sum(c.points or 0 for c in self.compare):g}"
                )
        if self.method == "splink" and any(c.points is not None for c in self.compare):
            problems.append(
                "`points` is for `method: rules`; splink uses the weights in `model`"
            )

        using = {c.field: c.using for c in self.compare}
        for g in self.never_accept_when:
            if g.field not in using:
                problems.append(
                    f"never_accept_when names '{g.field}', which `compare` does not"
                )
            elif g.years_apart and using[g.field] != "date":
                problems.append(f"`years_apart` on '{g.field}' needs `using: date`")
            elif g.is_ == "clearly_different" and using[g.field] not in (
                "person_name",
                "similar_text",
            ):
                problems.append(
                    f"`is: clearly_different` on '{g.field}' needs `using: person_name` or "
                    "`similar_text`; use `is: different`"
                )
        if "person_name" in using.values() and not self.never_accept_when:
            problems.append(
                "comparing a `person_name` needs `never_accept_when`: relatives share a surname and "
                "an address, so without a guard twins, and a parent and child, are joined"
            )
        links = [t.link for t in self.tables]
        if len(set(links)) != len(links):
            problems.append("`with` names the same link twice")
        if self.source_name in links:
            problems.append(
                f"`source_name` '{self.source_name}' is also the name of a link"
            )
        if problems:
            raise ValueError("; ".join(problems))
        return self


class GoldenRecordConfig(BaseModel):
    """One row per permanent id, read from a ``match`` contract's output."""

    model_config = ConfigDict(extra="forbid")
    key: str = Field(description="The permanent id column, such as `person_id`.")
    sources: List[str] = Field(
        min_length=1,
        description="The systems in the order they are trusted, by the names the match recorded. "
        "Each field takes the first one that has a value.",
    )
    prefer: Dict[str, List[str]] = Field(
        default_factory=dict,
        description="A different order for one field. Systems left out follow in the usual order.",
    )

    @model_validator(mode="after")
    def _known_sources(self) -> "GoldenRecordConfig":
        for label, names in [("sources", self.sources), *self.prefer.items()]:
            if len(set(names)) != len(names):
                raise ValueError(f"golden_record {label} names a system twice")
            unknown = [n for n in names if n not in self.sources]
            if unknown:
                raise ValueError(
                    f"prefer.{label} names {', '.join(unknown)}, not in `sources`"
                )
        return self


def _get(obj: Any, name: str) -> Any:
    return obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)


def matching_problems(contract: Any) -> List[str]:
    """What stops this contract's ``match`` / ``golden_record`` from running (empty = nothing).

    One function for the validator and the runtime, so they cannot disagree. Reads a strict or a
    runtime contract.
    """
    match, golden = _get(contract, "match"), _get(contract, "golden_record")
    if match is None and golden is None:
        return []
    if match is not None and golden is not None:
        return [
            "`match` and `golden_record` belong in two contracts: the first produces the link "
            "table, the second reads it"
        ]
    problems: List[str] = []
    block = "match" if match is not None else "golden_record"
    columns = {f.name for f in (_get(_get(contract, "model"), "fields") or [])}
    if match is not None:
        missing = [
            c for c in (match.id_name, RECORD_SOURCE, RECORD_KEY) if c not in columns
        ]
        if missing:
            problems.append(f"match: `model.fields` must declare {', '.join(missing)}")
        links = {link.name for link in (_get(contract, "links") or [])}
        unknown = [t.link for t in match.tables if t.link not in links]
        if unknown:
            problems.append(f"match: `with` names {', '.join(unknown)}, not in `links`")
    else:
        missing = [c for c in (golden.key, *golden.prefer) if c not in columns]
        if missing:
            problems.append(
                f"golden_record: `model.fields` must declare {', '.join(missing)}"
            )
    source = _get(contract, "source")
    mode = str(_get(source, "load_mode") or "full").lower()
    if mode != "full":
        problems.append(
            f"{block}: needs `source.load_mode: full`, got `{mode}`; a new record must be compared "
            "with every record, not only today's"
        )
    materialization = _get(contract, "materialization")
    # A runtime contract always carries a materialization; only one somebody wrote counts.
    if materialization is not None and getattr(
        materialization, "model_fields_set", None
    ):
        strategy = str(_get(materialization, "strategy") or "append").lower()
        if strategy != "overwrite":
            problems.append(
                f"{block}: needs `materialization.strategy: overwrite`, got `{strategy}`; a record "
                "can move between ids, and its old row must go"
            )
    for name in ("external_logic", "extraction"):
        if _get(contract, name) is not None:
            problems.append(f"{block}: cannot be combined with `{name}`")
    return problems
