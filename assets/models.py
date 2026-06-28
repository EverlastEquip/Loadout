from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import models

from core import codes
from core.enums import (
    AssetEventKind,
    CustomFieldAppliesTo,
    CustomFieldType,
    StockAdjustmentReason,
    Status,
    TrackingMode,
)


class Category(models.Model):
    """Optional grouping for AssetTypes, e.g. "Strøm", "Lys" (spec §4.1).

    One level of nesting allowed via ``parent``.
    """

    name = models.CharField("navn", max_length=100)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="overkategori",
    )

    class Meta:
        verbose_name = "kategori"
        verbose_name_plural = "kategorier"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        # Keep the hierarchy to a single level (spec §4.1).
        if self.parent and self.parent.parent_id is not None:
            raise ValidationError(
                {"parent": "Kun ét niveau af kategorier er tilladt."}
            )


class AssetType(models.Model):
    """The model/template that many identical Assets share (spec §4.2)."""

    name = models.CharField("navn", max_length=150, unique=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="asset_types",
        verbose_name="kategori",
    )
    manufacturer = models.CharField("producent", max_length=150, blank=True)
    model_number = models.CharField("modelnummer", max_length=150, blank=True)
    description = models.TextField("beskrivelse", blank=True)
    image = models.ImageField("billede", upload_to="asset_types/", blank=True, null=True)

    # --- tracking mode (MS11 §9, Option B) --------------------------------
    tracking_mode = models.CharField(
        "sporingstilstand",
        max_length=12,
        choices=TrackingMode.choices,
        default=TrackingMode.SERIALIZED,
    )
    # Numeric barcode for a bulk type's bin (MS11 §8); filled in slice 2.
    number = models.PositiveBigIntegerField("stregkode", null=True, blank=True, unique=True)
    # Bulk stock: a single quantity + one home location/spot for the bin.
    quantity_total = models.PositiveIntegerField("antal i alt", default=0)
    location = models.ForeignKey(
        "locations.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bulk_types",
        verbose_name="lokation",
    )
    spot = models.ForeignKey(
        "locations.Spot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bulk_types",
        verbose_name="plads",
    )

    class Meta:
        verbose_name = "type"
        verbose_name_plural = "typer"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def is_bulk(self):
        return self.tracking_mode == TrackingMode.BULK

    def save(self, *args, **kwargs):
        # Bulk types get a numeric bin code (MS11 §8); serialized types don't.
        if self.is_bulk and self.number is None:
            self.number = codes.next_number("bulk_type")
        super().save(*args, **kwargs)

    def clean(self):
        # A type with existing units can't become bulk (bulk has no units).
        if self.is_bulk and self.pk and self.assets.exists():
            raise ValidationError(
                {"tracking_mode": "Typen har enheder og kan ikke gøres til bulk."}
            )

    # --- serialized aggregates --------------------------------------------
    @property
    def unit_count(self):
        """Number of (non-retired) Assets of this type."""
        return self.assets.exclude(status=Status.RETIRED).count()

    @property
    def available_count(self):
        """Assets currently available (status available, not on loan)."""
        return self.assets.filter(status=Status.AVAILABLE).count()

    # --- bulk aggregates ---------------------------------------------------
    @property
    def quantity_on_loan(self):
        """Bulk quantity currently out on open loans.

        Wired to loan lines in slice 4 (loans); 0 until then.
        """
        from loans.services import bulk_quantity_on_loan

        return bulk_quantity_on_loan(self)

    @property
    def quantity_available(self):
        """Bulk quantity available = total − on loan."""
        return max(0, self.quantity_total - self.quantity_on_loan)


class Asset(models.Model):
    """A unique physical unit with its own tag, location, and history (spec §4.3).

    Status and physical location are separate axes: ``status`` is the lifecycle
    state, while ``location``/``spot``/``container`` describe where it sits.
    """

    asset_tag = models.CharField(
        "enhedskode (gammel)", max_length=20, unique=True, blank=True,
        help_text="Tidligere præfiks-kode; bevares for bagudkompatibilitet.",
    )
    number = models.PositiveBigIntegerField(
        "stregkode", null=True, blank=True, unique=True,
        help_text="Numerisk kode (Code128); genereres automatisk.",
    )
    asset_type = models.ForeignKey(
        AssetType, on_delete=models.PROTECT, related_name="assets", verbose_name="type"
    )
    serial_number = models.CharField("serienummer", max_length=150, blank=True)
    status = models.CharField(
        "status", max_length=20, choices=Status.choices, default=Status.AVAILABLE
    )
    location = models.ForeignKey(
        "locations.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assets",
        verbose_name="lokation",
    )
    spot = models.ForeignKey(
        "locations.Spot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assets",
        verbose_name="plads",
    )
    container = models.ForeignKey(
        "containers.Container",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assets",
        verbose_name="kasse",
    )
    purchase_date = models.DateField("købsdato", null=True, blank=True)
    purchase_price = models.DecimalField(
        "købspris", max_digits=10, decimal_places=2, null=True, blank=True
    )
    supplier = models.CharField("leverandør", max_length=200, blank=True)
    warranty_until = models.DateField("garanti til", null=True, blank=True)
    notes = models.TextField("noter", blank=True)
    created_at = models.DateTimeField("oprettet", auto_now_add=True)
    updated_at = models.DateTimeField("opdateret", auto_now=True)

    class Meta:
        verbose_name = "enhed"
        verbose_name_plural = "enheder"
        ordering = ["asset_tag"]
        constraints = [
            # An Asset is either at a (location, spot) or in a container,
            # never free-floating in a location while containerised (spec §4.3).
            models.CheckConstraint(
                name="asset_not_in_container_and_location",
                condition=~(
                    models.Q(container__isnull=False)
                    & (
                        models.Q(location__isnull=False)
                        | models.Q(spot__isnull=False)
                    )
                ),
            ),
        ]

    def __str__(self):
        return f"{self.asset_tag} ({self.asset_type.name})"

    @classmethod
    def from_db(cls, db, field_names, values):
        # Remember loaded state so save() can log status/placement changes.
        instance = super().from_db(db, field_names, values)
        instance._orig_status = instance.status
        instance._orig_placement = (
            instance.location_id, instance.spot_id, instance.container_id
        )
        return instance

    def get_absolute_url(self):
        # SPA deep link (the React app owns these routes; MS10).
        return f"/assets/{self.pk}"

    def clean(self):
        # A spot must belong to the chosen location.
        if self.spot_id and not self.location_id:
            raise ValidationError({"spot": "Vælg en lokation for pladsen."})
        if self.spot_id and self.location_id and self.spot.location_id != self.location_id:
            raise ValidationError({"spot": "Pladsen hører ikke til den valgte lokation."})
        if self.container_id and (self.location_id or self.spot_id):
            raise ValidationError(
                "En enhed kan ikke både ligge i en kasse og have en lokation/plads."
            )

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        if not self.asset_tag:
            self.asset_tag = codes.next_asset_tag()
        if self.number is None:
            self.number = codes.next_number("asset")
        super().save(*args, **kwargs)
        self._log_events(is_new)

    def _log_events(self, is_new):
        """Record created / status-change / move events for the timeline (§3)."""
        from core.enums import AssetEventKind

        if is_new:
            AssetEvent.objects.create(
                asset=self, kind=AssetEventKind.CREATED, description="Enhed oprettet"
            )
        else:
            orig_status = getattr(self, "_orig_status", self.status)
            if orig_status != self.status:
                AssetEvent.objects.create(
                    asset=self,
                    kind=AssetEventKind.STATUS_CHANGE,
                    description=f"Status: {orig_status} → {self.status}",
                )
            orig_placement = getattr(
                self, "_orig_placement", (self.location_id, self.spot_id, self.container_id)
            )
            if orig_placement != (self.location_id, self.spot_id, self.container_id):
                AssetEvent.objects.create(
                    asset=self, kind=AssetEventKind.MOVE, description="Flyttet"
                )
        self._orig_status = self.status
        self._orig_placement = (self.location_id, self.spot_id, self.container_id)

    @property
    def effective_location(self):
        """Where the unit physically is: its container's location, or its own."""
        if self.container_id:
            return self.container.location
        return self.location


class CustomFieldDefinition(models.Model):
    """User-defined extra field on a type/asset/container (spec §4.8)."""

    name = models.CharField("navn", max_length=150)
    field_type = models.CharField(
        "felttype", max_length=10, choices=CustomFieldType.choices
    )
    options = models.TextField(
        "valgmuligheder",
        blank=True,
        help_text="Linjeadskilte valg; bruges kun for felttypen 'Valg'.",
    )
    required = models.BooleanField("påkrævet", default=False)
    applies_to = models.CharField(
        "gælder for", max_length=12, choices=CustomFieldAppliesTo.choices
    )
    target_asset_type = models.ForeignKey(
        AssetType,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="custom_field_definitions",
        verbose_name="måltype",
        help_text="Vælges når feltet gælder for en type.",
    )

    class Meta:
        verbose_name = "custom felt"
        verbose_name_plural = "custom felter"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        if self.applies_to == CustomFieldAppliesTo.ASSET_TYPE and not self.target_asset_type_id:
            raise ValidationError(
                {"target_asset_type": "Vælg en måltype når feltet gælder for en type."}
            )
        if self.applies_to != CustomFieldAppliesTo.ASSET_TYPE and self.target_asset_type_id:
            raise ValidationError(
                {"target_asset_type": "Måltype må kun sættes når feltet gælder for en type."}
            )

    def option_list(self):
        """Parsed choices for a ``select`` field."""
        return [line.strip() for line in self.options.splitlines() if line.strip()]

    def cast(self, raw):
        """Cast a stored text value into its Python type (spec §4.9).

        Raises ValidationError on a value that does not fit the field type.
        """
        if raw is None or raw == "":
            return None
        if self.field_type == CustomFieldType.TEXT:
            return str(raw)
        if self.field_type == CustomFieldType.NUMBER:
            try:
                return Decimal(str(raw))
            except (InvalidOperation, ValueError):
                raise ValidationError(f"'{raw}' er ikke et gyldigt tal.")
        if self.field_type == CustomFieldType.DATE:
            try:
                return date.fromisoformat(str(raw))
            except ValueError:
                raise ValidationError(f"'{raw}' er ikke en gyldig dato (ÅÅÅÅ-MM-DD).")
        if self.field_type == CustomFieldType.BOOL:
            return str(raw).strip().lower() in {"1", "true", "ja", "yes", "on"}
        if self.field_type == CustomFieldType.SELECT:
            value = str(raw)
            if value not in self.option_list():
                raise ValidationError(f"'{value}' er ikke en gyldig valgmulighed.")
            return value
        raise ValidationError(f"Ukendt felttype: {self.field_type}")


class CustomFieldValue(models.Model):
    """The stored value for a CustomFieldDefinition on an asset/container (spec §4.9)."""

    definition = models.ForeignKey(
        CustomFieldDefinition,
        on_delete=models.CASCADE,
        related_name="values",
        verbose_name="felt",
    )
    asset = models.ForeignKey(
        Asset,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="custom_field_values",
        verbose_name="enhed",
    )
    container = models.ForeignKey(
        "containers.Container",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="custom_field_values",
        verbose_name="kasse",
    )
    # Bulk types store custom field values at the type level (MS11 §9).
    asset_type = models.ForeignKey(
        AssetType,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="custom_field_values",
        verbose_name="type",
    )
    value = models.TextField("værdi", blank=True)

    class Meta:
        verbose_name = "custom feltværdi"
        verbose_name_plural = "custom feltværdier"
        constraints = [
            # Exactly one owner: an asset, a container, or a (bulk) type.
            models.CheckConstraint(
                name="custom_value_one_owner",
                condition=(
                    models.Q(asset__isnull=False, container__isnull=True, asset_type__isnull=True)
                    | models.Q(asset__isnull=True, container__isnull=False, asset_type__isnull=True)
                    | models.Q(asset__isnull=True, container__isnull=True, asset_type__isnull=False)
                ),
            ),
        ]

    def __str__(self):
        return f"{self.definition.name}: {self.value}"

    @property
    def python_value(self):
        """The value cast to its Python type per the definition."""
        return self.definition.cast(self.value)

    def clean(self):
        # Validate the raw value parses, and enforce 'required'.
        if self.definition_id:
            if self.definition.required and not str(self.value).strip():
                raise ValidationError({"value": "Dette felt er påkrævet."})
            # Triggers a ValidationError if the value does not fit the type.
            self.definition.cast(self.value)


class StockAdjustment(models.Model):
    """An audited change to a bulk type's quantity (MS11 §2/§9).

    Bulk types have no per-unit history; this log (buy-in / scrap / correction
    with a reason) provides basic auditability. ``quantity_after`` snapshots the
    resulting total so the log reads cleanly without recomputation.
    """

    asset_type = models.ForeignKey(
        AssetType,
        on_delete=models.CASCADE,
        related_name="stock_adjustments",
        verbose_name="type",
    )
    delta = models.IntegerField("ændring")
    reason = models.CharField("årsag", max_length=12, choices=StockAdjustmentReason.choices)
    note = models.CharField("note", max_length=255, blank=True)
    quantity_after = models.PositiveIntegerField("antal efter")
    created_at = models.DateTimeField("oprettet", auto_now_add=True)
    created_by = models.CharField("oprettet af", max_length=150, blank=True)

    class Meta:
        verbose_name = "lagerregulering"
        verbose_name_plural = "lagerreguleringer"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        sign = "+" if self.delta >= 0 else ""
        return f"{self.asset_type.name}: {sign}{self.delta} ({self.get_reason_display()})"


class AssetImage(models.Model):
    """A photo attached to a serialized asset (MS11 §3.1)."""

    asset = models.ForeignKey(
        Asset, on_delete=models.CASCADE, related_name="images", verbose_name="enhed"
    )
    image = models.ImageField("billede", upload_to="assets/images/")
    caption = models.CharField("billedtekst", max_length=200, blank=True)
    uploaded_at = models.DateTimeField("uploadet", auto_now_add=True)

    class Meta:
        verbose_name = "enhedsbillede"
        verbose_name_plural = "enhedsbilleder"
        ordering = ["-uploaded_at"]


class AssetAttachment(models.Model):
    """A document attached to a serialized asset, e.g. manual/cert (MS11 §3.2)."""

    asset = models.ForeignKey(
        Asset, on_delete=models.CASCADE, related_name="attachments", verbose_name="enhed"
    )
    file = models.FileField("fil", upload_to="assets/files/")
    name = models.CharField("navn", max_length=200, blank=True)
    uploaded_at = models.DateTimeField("uploadet", auto_now_add=True)

    class Meta:
        verbose_name = "enhedsbilag"
        verbose_name_plural = "enhedsbilag"
        ordering = ["-uploaded_at"]

    def save(self, *args, **kwargs):
        if not self.name and self.file:
            self.name = self.file.name.rsplit("/", 1)[-1]
        super().save(*args, **kwargs)


class AssetEvent(models.Model):
    """A timeline event for a serialized asset (MS11 §3.3).

    Auto-logged on creation, status change and move; merged with fault and
    service records when the history is assembled.
    """

    asset = models.ForeignKey(
        Asset, on_delete=models.CASCADE, related_name="events", verbose_name="enhed"
    )
    kind = models.CharField("art", max_length=20, choices=AssetEventKind.choices)
    description = models.CharField("beskrivelse", max_length=255)
    created_at = models.DateTimeField("tidspunkt", auto_now_add=True)
    created_by = models.CharField("af", max_length=150, blank=True)

    class Meta:
        verbose_name = "enhedshændelse"
        verbose_name_plural = "enhedshændelser"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.asset.number}: {self.get_kind_display()}"
