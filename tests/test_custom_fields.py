"""Custom fields: value casting per type and required enforcement (spec §12)."""

from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from assets.models import (
    Asset,
    AssetType,
    CustomFieldDefinition,
    CustomFieldValue,
)
from core.enums import CustomFieldAppliesTo, CustomFieldType

pytestmark = pytest.mark.django_db


def _def(field_type, **kwargs):
    return CustomFieldDefinition.objects.create(
        name=kwargs.pop("name", "Felt"),
        field_type=field_type,
        applies_to=kwargs.pop("applies_to", CustomFieldAppliesTo.ASSET),
        **kwargs,
    )


def test_cast_text():
    assert _def(CustomFieldType.TEXT).cast("hej") == "hej"


def test_cast_number():
    assert _def(CustomFieldType.NUMBER).cast("25.5") == Decimal("25.5")


def test_cast_number_invalid_raises():
    with pytest.raises(ValidationError):
        _def(CustomFieldType.NUMBER).cast("ikke-et-tal")


def test_cast_date():
    assert _def(CustomFieldType.DATE).cast("2026-06-20") == date(2026, 6, 20)


def test_cast_date_invalid_raises():
    with pytest.raises(ValidationError):
        _def(CustomFieldType.DATE).cast("20-06-2026")


def test_cast_bool():
    d = _def(CustomFieldType.BOOL)
    assert d.cast("ja") is True
    assert d.cast("0") is False


def test_cast_select_validates_options():
    d = _def(CustomFieldType.SELECT, options="rød\ngrøn\nblå")
    assert d.cast("grøn") == "grøn"
    with pytest.raises(ValidationError):
        d.cast("gul")


def test_empty_value_casts_to_none():
    assert _def(CustomFieldType.NUMBER).cast("") is None


def test_required_value_enforced_on_clean():
    at = AssetType.objects.create(name="Kabel")
    asset = Asset.objects.create(asset_type=at)
    d = _def(CustomFieldType.TEXT, required=True, name="Påkrævet")
    value = CustomFieldValue(definition=d, asset=asset, value="")
    with pytest.raises(ValidationError):
        value.clean()
    # A non-empty value passes.
    value.value = "noget"
    value.clean()


def test_python_value_round_trip():
    at = AssetType.objects.create(name="Kabel")
    asset = Asset.objects.create(asset_type=at)
    d = _def(CustomFieldType.NUMBER, name="Længde")
    value = CustomFieldValue.objects.create(definition=d, asset=asset, value="30")
    assert value.python_value == Decimal("30")
