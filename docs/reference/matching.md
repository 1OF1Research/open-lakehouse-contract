# Record matching and the golden record

Two systems hold the same person under different ids, and one of them has the name misspelt. `match` finds which records belong together. `golden_record` then builds one row per person.

They are two contracts, because they produce two tables:

| Contract | Block | One row is |
|---|---|---|
| `gold_person_link` | `match` | One source record, and the permanent id it belongs to |
| `gold_person` | `golden_record` | One person, each value from the most trusted system that has it |

Both read clean Silver tables and belong in Gold. Facts join through the link table, so run it before them.

## Choose a method

| Your data | `method` |
|---|---|
| Both sides share a reliable id | `exact` |
| A small table, or one or two fields to compare | `rules`: you set the points |
| People or companies, three or more fields, plenty of varied records | `splink`: weights learned from the data |

There is no fallback from one method to another. They score differently, so a silent switch could join different people.

## `rules`

```yaml
version: 1.0.0
info: {title: Person link, target_layer: gold}
source: {type: table, path: "table:silver_resident"}
links:
  - {name: silver_elector, type: table, table: silver_elector}
match:
  name: person
  method: rules
  source_name: silver_resident
  key: resident_id
  with:
    - {link: silver_elector, key: elector_id, fields: {first_name: given_name}}
  compare:                                   # points add up to 100
    - {field: date_of_birth, using: date, points: 40}
    - {field: last_name, using: person_name, points: 25}
    - {field: first_name, using: person_name, points: 20}
    - {field: uprn, using: exact, points: 15}
  only_compare_when_same: [date_of_birth, uprn, [first_name, last_name]]
  never_accept_when:
    - {field: first_name, is: clearly_different}
    - {field: date_of_birth, years_apart: 10}
  accept_at: 90
  review_at: 75
materialization: {strategy: overwrite, format: delta}
model:
  fields:
    - {name: person_id, type: string}
    - {name: record_source, type: string}
    - {name: record_key, type: string}
    - {name: match_result, type: string}
    - {name: first_name, type: string, pii: true}
    - {name: last_name, type: string, pii: true}
    - {name: date_of_birth, type: date, pii: true}
    - {name: uprn, type: string}
```

| Key | Meaning |
|---|---|
| `source_name` | The name this contract's own records are stored under. Permanent. |
| `key` | The column that identifies a record. Must be filled in and unique. |
| `with` | The other tables, by their `links` name. Leave it out to find repeats inside one table. |
| `compare` | What to compare and how: `exact`, `similar_text`, `person_name`, `date`. |
| `only_compare_when_same` | Two records are compared when **any** entry agrees. Keeps a large table fast. |
| `never_accept_when` | Pairs that always go to a person. Required when a `person_name` is compared: relatives share a surname and an address. |
| `accept_at`, `review_at` | Join at this score; ask a person from this score. |

## `exact`

```yaml
match:
  name: property
  method: exact
  source_name: silver_repair
  key: repair_id
  with: [{link: silver_property, key: property_id}]
  on: [uprn]
```

## `splink`

As `rules`, with three differences: no `points`, limits between 0 and 1, and `model`, the name of the approved weights. A run never learns new weights.

## What each record becomes

| `match_result` | Meaning |
|---|---|
| `matched` | Joined to at least one other record |
| `review` | Close to another record; kept apart until a person decides |
| `not_matched` | No record is close enough. It still gets its own id. |
| `not_compared` | Every field that would find a candidate is empty |

No match is **not** a quality failure, so nothing is quarantined for it.

## The golden record

```yaml
source: {type: table, path: "table:gold_person_link"}
golden_record:
  key: person_id
  sources: [silver_resident, silver_elector]     # most trusted first
  prefer:
    last_name: [silver_elector]                  # a different order for one field
materialization: {strategy: overwrite, format: delta}
```

Each column in `model.fields` takes the first value that is filled in, in the order of trust.

## Erasure and retention

LakeLogic Core clears an erased person's record from the link table, the golden record, and the reasons, answers and ids kept beside the run log. Mark names and contact fields with `pii: true`, or there is nothing for it to clear in the first two.

Only the record the request names is erased. Records matched to it in other systems are counted in the log, because a match can be wrong: make a request for each one, or make one request by the permanent id.

```yaml
compliance:
  retention: {period: P2Y}
```

On the matching contract, this removes matching history older than the period on each run. The ids and answers still in force are kept.

## What the validator refuses

- A key that does not belong to the method, or points that do not add up to 100.
- `review_at` above `accept_at`.
- `splink` without a `model`.
- A person's name compared without a guard.
- `source.load_mode` other than `full`, or a `materialization.strategy` other than `overwrite`. A new record must be compared with every record, and a record can move between ids.
