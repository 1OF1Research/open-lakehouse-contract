"""``quarantine.documents``: how many rejected documents fail a run. Documents only."""

import pytest
from pydantic import ValidationError

from olc.models import OLCContractV1


def _contract(documents, extraction=True):
    doc = {
        "version": "1.0.0",
        "info": {"title": "Invoices"},
        "dataset": "invoices",
        "model": {"fields": [{"name": "file_path", "type": "string"}]},
        "quarantine": {"enabled": True, "documents": documents},
    }
    if extraction:
        doc["extraction"] = {"provider": "document"}
    return OLCContractV1.model_validate(doc)


def test_it_defaults_to_more_than_half_over_ten():
    limit = _contract({}).quarantine.documents
    assert (limit.fail_above_rejected, limit.over_at_least) == (0.5, 10)
    assert (
        _contract({"fail_above_rejected": 0.2}).quarantine.documents.fail_above_rejected
        == 0.2
    )


def test_it_is_refused_on_a_table_that_reads_no_documents():
    with pytest.raises(
        ValidationError, match="only for a contract that reads documents"
    ):
        _contract({}, extraction=False)


@pytest.mark.parametrize(
    "wrong", [{"fail_above_rejected": 50}, {"over_at_least": 0}, {"min_documents": 5}]
)
def test_a_wrong_setting_is_refused(wrong):
    with pytest.raises(ValidationError):
        _contract(wrong)
