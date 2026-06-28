"""Seed a demo dataset for the MS11 review (§10).

Destructive: clears the domain tables and rebuilds a small, representative
dataset that shows every MS11 change — tracking modes, numeric barcodes,
grouped inventory, mixed loans, edit states and pick lists.

    python manage.py seed_demo
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from assets.models import (
    Asset,
    AssetAttachment,
    AssetEvent,
    AssetImage,
    AssetType,
    Category,
    CustomFieldDefinition,
    CustomFieldValue,
    StockAdjustment,
)
from assets.services import apply_stock_adjustment
from containers.models import Container, PackListItem
from containers.services import pack_asset
from core.enums import (
    CustomFieldAppliesTo,
    CustomFieldType,
    LoanKind,
    PickListKind,
    PickListStatus,
    StockAdjustmentReason,
    Status,
    TrackingMode,
)
from documents.models import PickList, PickListLine
from loans.models import Customer, Loan, LoanAllocation, LoanLine
from loans.services import check_out_loan, return_loan


class Command(BaseCommand):
    help = "Seed a demo dataset for the MS11 review (clears domain data first)."

    def handle(self, *args, **options):
        with transaction.atomic():
            self._clear()
            self._seed()
        self.stdout.write(self.style.SUCCESS("Demo-data oprettet (MS11)."))

    def _clear(self):
        for model in [
            LoanAllocation, LoanLine, Loan, PickListLine, PickList, PackListItem,
            CustomFieldValue, AssetImage, AssetAttachment, AssetEvent, StockAdjustment,
            Asset, CustomFieldDefinition, AssetType, Container, Customer,
        ]:
            model.objects.all().delete()
        # Locations/categories are recreated by get_or_create below.

    def _seed(self):
        from locations.models import Location, Spot

        stroem = Category.objects.get_or_create(name="Strøm")[0]
        lys = Category.objects.get_or_create(name="Lys")[0]
        kabler = Category.objects.get_or_create(name="Kabler")[0]
        vaerk = Location.objects.get_or_create(name="Værksted")[0]
        reol = Spot.objects.get_or_create(location=vaerk, name="Reol 1")[0]

        # --- serialized type with ~8 units (one faulty) -------------------
        tavle = AssetType.objects.create(
            name="Byggestrømstavle 32A", category=stroem, manufacturer="PCE",
            tracking_mode=TrackingMode.SERIALIZED,
        )
        tavler = [
            Asset.objects.create(asset_type=tavle, location=vaerk, spot=reol,
                                 serial_number=f"PCE-{i:03d}")
            for i in range(8)
        ]
        tavler[7].status = Status.FAULTY
        tavler[7].save()

        par = AssetType.objects.create(name="PAR64 spot", category=lys, tracking_mode=TrackingMode.SERIALIZED)
        pars = [Asset.objects.create(asset_type=par, location=vaerk, spot=reol) for _ in range(6)]

        # --- bulk type (qty 100) with a type-level custom field + log -----
        kabel = AssetType.objects.create(
            name="10m 3G1.5 kabel", category=kabler, tracking_mode=TrackingMode.BULK,
            location=vaerk, spot=reol, quantity_total=80,
        )
        tvaersnit = CustomFieldDefinition.objects.create(
            name="Tværsnit (mm²)", field_type=CustomFieldType.TEXT,
            applies_to=CustomFieldAppliesTo.ASSET_TYPE, target_asset_type=kabel,
        )
        CustomFieldValue.objects.create(definition=tvaersnit, asset_type=kabel, value="1.5")
        apply_stock_adjustment(kabel, delta=20, reason=StockAdjustmentReason.BUY_IN,
                               note="Levering", created_by="demo")  # -> 100

        # --- container with a missing item --------------------------------
        case = Container.objects.create(name="Lys-case 1", location=vaerk)
        PackListItem.objects.create(container=case, asset_type=par, quantity=4)
        for p in pars[:3]:  # only 3 of 4 expected -> one missing
            pack_asset(p, case)

        # --- customer + active loan (mixed lines) -------------------------
        kunde = Customer.objects.create(name="Festival ApS", contact="book@festival.dk")
        active = Loan.objects.create(
            kind=LoanKind.RENTAL, customer=kunde, due_at=timezone.now() + timedelta(days=3)
        )
        LoanLine.objects.create(loan=active, asset_type=tavle, quantity=2)   # serialized type+qty
        LoanLine.objects.create(loan=active, asset_type=kabel, quantity=25)  # bulk type+qty
        LoanLine.objects.create(loan=active, asset=tavler[0])               # specific unit
        check_out_loan(active)

        # --- returned loan ------------------------------------------------
        past = Loan.objects.create(kind=LoanKind.INTERNAL, job_reference="Service-gig",
                                   due_at=timezone.now() - timedelta(days=5))
        LoanLine.objects.create(loan=past, asset=pars[5])
        check_out_loan(past)
        return_loan(past)

        # --- pick lists: draft + completed --------------------------------
        draft = PickList.objects.create(kind=PickListKind.ADHOC, title="Til festival",
                                        status=PickListStatus.DRAFT, created_by="demo")
        PickListLine.objects.create(picklist=draft, asset_type=tavle, quantity=2)
        PickListLine.objects.create(picklist=draft, asset_type=kabel, quantity=25)

        completed = PickList.objects.create(kind=PickListKind.CONTAINER_PACKLIST,
                                            title="Pakkeliste – Lys-case 1",
                                            status=PickListStatus.COMPLETED, linked_container=case,
                                            created_by="demo")
        PickListLine.objects.create(picklist=completed, asset_type=par, quantity=4, picked=True)

        self.stdout.write(
            f"  typer: {AssetType.objects.count()}, enheder: {Asset.objects.count()}, "
            f"kasser: {Container.objects.count()}, udlejninger: {Loan.objects.count()}, "
            f"pluklister: {PickList.objects.count()}"
        )
