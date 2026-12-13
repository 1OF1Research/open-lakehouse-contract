"""The contract's ``match`` and ``golden_record`` blocks."""

import copy
import re
import unittest
from pathlib import Path

from pydantic import ValidationError

from olc.models import load_strict
from olc.yaml_compat import safe_load

FIELDS = [
    {"name": n, "type": "string"}
    for n in (
        "person_id",
        "record_source",
        "record_key",
        "first_name",
        "last_name",
        "dob",
    )
]
PERSON = {
    "name": "person",
    "source_name": "silver_resident",
    "key": "resident_id",
    "with": [
        {"link": "silver_elector", "key": "elector_id", "fields": {"dob": "birth_date"}}
    ],
    "compare": [
        {"field": "dob", "using": "date", "points": 50},
        {"field": "last_name", "using": "person_name", "points": 30},
        {"field": "first_name", "using": "person_name", "points": 20},
    ],
    "only_compare_when_same": ["dob", ["first_name", "last_name"]],
    "never_accept_when": [
        {"field": "first_name", "is": "clearly_different"},
        {"field": "dob", "years_apart": 10},
    ],
}
RULES = {**PERSON, "method": "rules", "accept_at": 90, "review_at": 75}
SPLINK = {
    **PERSON,
    "method": "splink",
    "accept_at": 0.999,
    "review_at": 0.5,
    "model": "person_v1",
    "compare": [
        {k: v for k, v in c.items() if k != "points"} for c in PERSON["compare"]
    ],
}
EXACT = {
    "name": "person",
    "method": "exact",
    "source_name": "silver_resident",
    "key": "resident_id",
    "with": ["silver_elector"],
    "on": ["nhs_number"],
}


def contract(match=None, **extra):
    return {
        "version": "1.0.0",
        "info": {"title": "Person link"},
        "links": [{"name": "silver_elector", "path": "x"}],
        "model": {"fields": copy.deepcopy(FIELDS)},
        **({"match": match} if match else {}),
        **extra,
    }


class MatchTests(unittest.TestCase):
    def refused(self, document, *words):
        with self.assertRaises(ValidationError) as caught:
            load_strict(document)
        for word in words:
            self.assertIn(word, str(caught.exception))

    def test_each_method_is_accepted(self):
        for block in (EXACT, RULES, SPLINK):
            with self.subTest(block["method"]):
                m = load_strict(contract(block)).match
                self.assertEqual((m.method, m.id_name), (block["method"], "person_id"))
        self.assertEqual(
            load_strict(contract(EXACT)).match.tables[0].link, "silver_elector"
        )

    def test_a_wrong_block_is_refused_by_name(self):
        for change, word in (
            ({"accept_at": 70}, "review_at 75"),
            ({"accept_at": 101}, "<= 100"),
            ({"accept_at": None}, "accept_at"),
            ({"only_compare_when_same": []}, "only_compare_when_same"),
            ({"model": "person_v1"}, "splink"),
            ({"on": ["dob"]}, "`on`"),
            ({"never_accept_when": []}, "twins"),
            ({"never_accept_when": [{"field": "uprn", "is": "different"}]}, "uprn"),
            (
                {"never_accept_when": [{"field": "last_name", "years_apart": 5}]},
                "using: date",
            ),
            (
                {"never_accept_when": [{"field": "dob", "is": "clearly_different"}]},
                "is: different",
            ),
            ({"never_accept_when": [{"field": "dob"}]}, "exactly one"),
            ({"compare": PERSON["compare"][:2]}, "add up to 100"),
            ({"compare": [*PERSON["compare"], PERSON["compare"][0]]}, "compared twice"),
            ({"method": "fuzzy"}, "splink"),
            ({"with": ["silver_other"]}, "silver_other"),
            ({"with": ["silver_elector", "silver_elector"]}, "twice"),
            ({"source_name": "silver_elector"}, "source_name"),
            ({"acept_at": 90}, "acept_at"),
            ({"id_column": "master_id"}, "master_id"),
        ):
            with self.subTest(change):
                self.refused(contract({**RULES, **change}), word)

    def test_splink_needs_an_approved_model_and_no_points(self):
        self.refused(contract({**SPLINK, "model": None}), "never learns")
        self.refused(contract({**SPLINK, "compare": PERSON["compare"]}), "`points`")
        self.refused(contract({**SPLINK, "accept_at": 90}), "<= 1")

    def test_exact_does_not_take_scoring_keys(self):
        self.refused(contract({**EXACT, "accept_at": 90}), "accept_at")
        self.refused(contract({**EXACT, "on": []}), "`on`")

    def test_every_record_is_compared_and_old_rows_go(self):
        self.refused(
            contract(RULES, source={"type": "table", "load_mode": "incremental"}),
            "load_mode",
        )
        self.refused(
            contract(RULES, materialization={"strategy": "merge"}), "overwrite"
        )
        # The default is append, which would double the table on the second run.
        self.refused(contract(RULES, materialization={"format": "delta"}), "append")
        load_strict(contract(RULES, materialization={"strategy": "overwrite"}))


class GoldenRecordTests(unittest.TestCase):
    GOLDEN = {
        "key": "person_id",
        "sources": ["silver_resident", "silver_elector"],
        "prefer": {"last_name": ["silver_elector"]},
    }

    def test_it_is_accepted_and_names_only_known_systems_and_columns(self):
        load_strict(contract(golden_record=self.GOLDEN))
        for change, word in (
            ({"prefer": {"last_name": ["crm"]}}, "crm"),
            ({"prefer": {"shoe_size": ["silver_elector"]}}, "shoe_size"),
            ({"sources": ["a", "a"]}, "twice"),
            ({"key": "party_id"}, "party_id"),
        ):
            with self.subTest(change), self.assertRaises(ValidationError) as caught:
                load_strict(contract(golden_record={**self.GOLDEN, **change}))
            self.assertIn(word, str(caught.exception))

    def test_match_and_golden_record_are_two_contracts(self):
        with self.assertRaises(ValidationError):
            load_strict(contract(RULES, golden_record=self.GOLDEN))


class DocsTests(unittest.TestCase):
    def test_every_example_in_the_guide_validates(self):
        page = (
            Path(__file__).resolve().parents[1] / "docs" / "reference" / "matching.md"
        )
        blocks = [
            safe_load(b)
            for b in re.findall(
                r"```yaml\n(.*?)```", page.read_text(encoding="utf-8"), re.S
            )
        ]
        self.assertEqual(len(blocks), 4)
        load_strict(blocks[0])
        load_strict(
            {
                **blocks[0],
                **blocks[1],
                "links": [{"name": "silver_property", "path": "x"}],
                "model": {
                    "fields": [
                        {"name": n, "type": "string"}
                        for n in ("property_id", "record_source", "record_key")
                    ]
                },
            }
        )
        load_strict(
            {**{k: v for k, v in blocks[0].items() if k != "match"}, **blocks[2]}
        )
        load_strict({**blocks[0], **blocks[3]})


if __name__ == "__main__":
    unittest.main()
