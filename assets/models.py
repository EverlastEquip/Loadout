from datetime import date
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import models

from core import codes
from core.enums import CustomFieldAppliesTo, CustomFieldType, Status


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

    class Meta:
        verbose_name = "type"
        verbose_name_plural = "typer"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def unit_count(self):
        """Number of (non-retired) Assets of this type."""
        return self.assets.exclude(status=Status.RETIRED).count()

    @property
    def available_count(self):
        """Assets currently available (status available, not on loan)."""
        return self.assets.filter(status=Status.AVAILABLE).count()


class Asset(models.Model):
    """A unique physical unit with its own tag, location, and history (spec §4.3).

    Status and physical location are separate axes: ``status`` is the lifecycle
    state, while ``location``/``spot``/``container`` describe where it sits.
    """

    asset_tag = models.CharField(
        "enhedskode", max_length=20, unique=True, blank=True,
        help_text="Genereres automatisk (fx AST-000123).",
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

    def get_absolute_url(self):
        from django.urls import reverse

        return reverse("assets:asset_detail", args=[self.pk])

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
        if not self.asset_tag:
            self.asset_tag = codes.next_asset_tag()
        super().save(*args, **kwargs)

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
    value = models.TextField("værdi", blank=True)

    class Meta:
        verbose_name = "custom feltværdi"
        verbose_name_plural = "custom feltværdier"
        constraints = [
            # Exactly one owner: an asset XOR a container.
            models.CheckConstraint(
                name="custom_value_one_owner",
                condition=(
                    models.Q(asset__isnull=False, container__isnull=True)
                    | models.Q(asset__isnull=True, container__isnull=False)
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
