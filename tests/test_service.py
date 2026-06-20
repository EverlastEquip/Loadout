"""Milestone 4: fault/service status transitions (spec §4.11, §5.4, §12)."""

import pytest

from assets.models import Asset, AssetType
from core.enums import FaultStatus, Status
from service.models import FaultReport
from service.services import (
    report_fault,
    resolve_fault,
    return_to_available,
    send_to_service,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def asset():
    at = AssetType.objects.create(name="Tavle")
    return Asset.objects.create(asset_type=at, status=Status.AVAILABLE)


def test_report_fault_sets_asset_faulty(asset):
    fault = report_fault(asset, reported_by="MML", description="Brummer")
    asset.refresh_from_db()
    assert asset.status == Status.FAULTY
    assert fault.status == FaultStatus.OPEN


def test_creating_faultreport_directly_also_transitions(asset):
    # Even a plain create (e.g. via admin add form) flips the asset.
    FaultReport.objects.create(asset=asset, reported_by="MML", description="X")
    asset.refresh_from_db()
    assert asset.status == Status.FAULTY


def test_resolve_returns_asset_to_available(asset):
    fault = report_fault(asset, reported_by="MML", description="Brummer")
    resolve_fault(fault, resolution="Skiftede sikring")
    asset.refresh_from_db()
    fault.refresh_from_db()
    assert fault.status == FaultStatus.RESOLVED
    assert fault.resolved_at is not None
    assert asset.status == Status.AVAILABLE


def test_resolve_can_send_to_service(asset):
    fault = report_fault(asset, reported_by="MML", description="Brummer")
    resolve_fault(fault, return_to=Status.IN_SERVICE)
    asset.refresh_from_db()
    assert asset.status == Status.IN_SERVICE


def test_asset_stays_faulty_until_last_fault_resolved(asset):
    f1 = report_fault(asset, reported_by="MML", description="A")
    f2 = report_fault(asset, reported_by="MML", description="B")
    resolve_fault(f1)
    asset.refresh_from_db()
    assert asset.status == Status.FAULTY  # f2 still open
    resolve_fault(f2)
    asset.refresh_from_db()
    assert asset.status == Status.AVAILABLE


def test_report_fault_leaves_retired_asset_untouched():
    at = AssetType.objects.create(name="Tavle")
    retired = Asset.objects.create(asset_type=at, status=Status.RETIRED)
    report_fault(retired, reported_by="MML", description="Brummer")
    retired.refresh_from_db()
    assert retired.status == Status.RETIRED


def test_send_to_service_and_return(asset):
    send_to_service(asset)
    asset.refresh_from_db()
    assert asset.status == Status.IN_SERVICE
    return_to_available(asset)
    asset.refresh_from_db()
    assert asset.status == Status.AVAILABLE


def test_return_to_available_blocked_by_open_fault(asset):
    report_fault(asset, reported_by="MML", description="Brummer")
    return_to_available(asset)
    asset.refresh_from_db()
    assert asset.status == Status.FAULTY  # open fault blocks return


# --- admin action flows ---------------------------------------------------


@pytest.fixture
def admin_client(client, django_user_model):
    django_user_model.objects.create_superuser(username="admin", password="pw")
    client.login(username="admin", password="pw")
    return client


def test_admin_report_fault_action(admin_client, asset):
    resp = admin_client.post(
        "/admin/assets/asset/",
        {
            "action": "report_fault_action",
            "_selected_action": [str(asset.pk)],
            "apply": "1",
            "description": "Brummer",
            "severity": "high",
            "reported_by": "MML",
        },
        follow=True,
    )
    assert resp.status_code == 200
    asset.refresh_from_db()
    assert asset.status == Status.FAULTY
    assert asset.fault_reports.count() == 1


def test_admin_resolve_action(admin_client, asset):
    fault = report_fault(asset, reported_by="MML", description="Brummer")
    resp = admin_client.post(
        "/admin/service/faultreport/",
        {
            "action": "resolve_selected",
            "_selected_action": [str(fault.pk)],
            "apply": "1",
            "resolution": "Fikset",
            "return_to": Status.AVAILABLE,
        },
        follow=True,
    )
    assert resp.status_code == 200
    asset.refresh_from_db()
    assert asset.status == Status.AVAILABLE
