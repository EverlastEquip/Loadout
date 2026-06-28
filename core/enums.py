"""Shared enumerations used across Loadout.

Labels are Danish (user-facing, spec §2); the stored values are English code
terms. Keeping the choices here avoids duplicating the Asset/Container status
set and keeps the glossary consistent.
"""

from django.db import models


class Status(models.TextChoices):
    """Lifecycle status shared by Asset and Container (spec §4.3/§4.4)."""

    AVAILABLE = "available", "Tilgængelig"
    ON_LOAN = "on_loan", "Udlejet"
    IN_SERVICE = "in_service", "På service"
    FAULTY = "faulty", "Defekt"
    RETIRED = "retired", "Kasseret"


class TrackingMode(models.TextChoices):
    """How an AssetType tracks stock (MS11 §9, Option B)."""

    SERIALIZED = "serialized", "Per enhed (serienummereret)"
    BULK = "bulk", "Antal (bulk)"


class StockAdjustmentReason(models.TextChoices):
    """Why a bulk type's quantity changed (MS11 §2/§9)."""

    BUY_IN = "buy_in", "Indkøb"
    SCRAP = "scrap", "Kassering"
    CORRECTION = "correction", "Korrektion"


class AssetEventKind(models.TextChoices):
    """Audit timeline event kinds for a serialized asset (MS11 §3)."""

    CREATED = "created", "Oprettet"
    STATUS_CHANGE = "status_change", "Statusændring"
    MOVE = "move", "Flytning"
    CLONE = "clone", "Klonet"


class ContainerKind(models.TextChoices):
    CASE = "case", "Kasse"
    FLIGHTCASE = "flightcase", "Flightcase"
    BOX = "box", "Boks"
    OTHER = "other", "Andet"


class CustomFieldType(models.TextChoices):
    TEXT = "text", "Tekst"
    NUMBER = "number", "Tal"
    DATE = "date", "Dato"
    BOOL = "bool", "Ja/nej"
    SELECT = "select", "Valg"


class CustomFieldAppliesTo(models.TextChoices):
    ASSET_TYPE = "asset_type", "Type (alle enheder)"
    ASSET = "asset", "Enkelt enhed"
    CONTAINER = "container", "Kasse"


class ServiceRecordType(models.TextChoices):
    INSPECTION = "inspection", "Inspektion"
    REPAIR = "repair", "Reparation"
    MAINTENANCE = "maintenance", "Vedligehold"


class FaultSeverity(models.TextChoices):
    LOW = "low", "Lav"
    MEDIUM = "medium", "Mellem"
    HIGH = "high", "Høj"


class FaultStatus(models.TextChoices):
    OPEN = "open", "Åben"
    IN_PROGRESS = "in_progress", "I gang"
    RESOLVED = "resolved", "Løst"


class LoanKind(models.TextChoices):
    RENTAL = "rental", "Udlejning (kunde)"
    INTERNAL = "internal", "Internt job"


class LoanStatus(models.TextChoices):
    RESERVED = "reserved", "Reserveret"
    OUT = "out", "Udleveret"
    RETURNED = "returned", "Returneret"
    OVERDUE = "overdue", "Overskredet"


class PickListKind(models.TextChoices):
    CONTAINER_PACKLIST = "container_packlist", "Kasse-pakkeliste"
    LOAN = "loan", "Udlejning"
    ADHOC = "adhoc", "Ad hoc"


class PickListStatus(models.TextChoices):
    DRAFT = "draft", "Kladde"
    PRINTED = "printed", "Printet"
    PICKED = "picked", "Plukket"
    COMPLETED = "completed", "Afsluttet"
