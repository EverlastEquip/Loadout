from django.db import models

from core import codes
from core.enums import ContainerKind, Status


class Container(models.Model):
    """A unique case/flightcase that holds Assets (spec §4.4).

    Current contents = the Assets whose ``container`` points here. Expected
    contents = the PackListItem template, used to flag missing items.
    """

    code = models.CharField(
        "kode (gammel)", max_length=20, unique=True, blank=True,
        help_text="Tidligere præfiks-kode; bevares for bagudkompatibilitet.",
    )
    number = models.PositiveBigIntegerField(
        "stregkode", null=True, blank=True, unique=True,
        help_text="Numerisk kode (Code128); genereres automatisk.",
    )
    name = models.CharField("navn", max_length=150)
    kind = models.CharField(
        "type", max_length=12, choices=ContainerKind.choices, default=ContainerKind.CASE
    )
    location = models.ForeignKey(
        "locations.Location",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="containers",
        verbose_name="lokation",
    )
    spot = models.ForeignKey(
        "locations.Spot",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="containers",
        verbose_name="plads",
    )
    status = models.CharField(
        "status", max_length=20, choices=Status.choices, default=Status.AVAILABLE
    )
    notes = models.TextField("noter", blank=True)

    class Meta:
        verbose_name = "kasse"
        verbose_name_plural = "kasser"
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} ({self.name})"

    def get_absolute_url(self):
        return f"/containers/{self.pk}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = codes.next_container_code()
        if self.number is None:
            self.number = codes.next_number("container")
        super().save(*args, **kwargs)


class PackListItem(models.Model):
    """A line of a Container's expected contents (spec §4.7).

    Either a type + quantity, or a specific Asset.
    """

    container = models.ForeignKey(
        Container,
        on_delete=models.CASCADE,
        related_name="packlist_items",
        verbose_name="kasse",
    )
    asset_type = models.ForeignKey(
        "assets.AssetType",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="packlist_items",
        verbose_name="type",
    )
    asset = models.ForeignKey(
        "assets.Asset",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="packlist_items",
        verbose_name="enhed",
    )
    quantity = models.PositiveIntegerField("antal", default=1)

    class Meta:
        verbose_name = "pakkelinje"
        verbose_name_plural = "pakkelinjer"
        constraints = [
            # A line is either a type line or a specific-unit line.
            models.CheckConstraint(
                name="packlistitem_type_xor_asset",
                condition=(
                    models.Q(asset_type__isnull=False, asset__isnull=True)
                    | models.Q(asset_type__isnull=True, asset__isnull=False)
                ),
            ),
        ]

    def __str__(self):
        target = self.asset or self.asset_type
        return f"{self.container.code}: {self.quantity}× {target}"
