"""Code generation: format, uniqueness, no reuse (spec §7.3, §12)."""

import re

import pytest

from core import codes
from core.models import CodeSequence

pytestmark = pytest.mark.django_db


def test_asset_tag_format_and_increment():
    first = codes.next_asset_tag()
    second = codes.next_asset_tag()
    assert re.fullmatch(r"AST-\d{6}", first)
    assert first == "AST-000001"
    assert second == "AST-000002"


def test_container_code_format():
    assert re.fullmatch(r"CASE-\d{4}", codes.next_container_code())


def test_loan_and_picklist_codes_are_year_scoped():
    loan = codes.next_loan_code()
    pick = codes.next_picklist_code()
    assert re.fullmatch(r"LOAN-\d{4}-\d{4}", loan)
    assert re.fullmatch(r"PICK-\d{4}-\d{4}", pick)


def test_codes_are_unique_across_many():
    issued = {codes.next_asset_tag() for _ in range(50)}
    assert len(issued) == 50


def test_codes_are_never_reused_after_delete():
    """Deleting consumers must not free a number for reuse (counter-backed)."""
    from assets.models import Asset, AssetType

    at = AssetType.objects.create(name="Testtype")
    a1 = Asset.objects.create(asset_type=at)
    tag1 = a1.asset_tag
    a1.delete()
    a2 = Asset.objects.create(asset_type=at)
    assert a2.asset_tag != tag1
    # The sequence value reflects total issued, not surviving rows.
    seq = CodeSequence.objects.get(key="AST")
    assert seq.value == 2
