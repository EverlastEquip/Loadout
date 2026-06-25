from django.db import models

from core import codes
from core.enums import PickListKind, PickListStatus


class PickList(models.Model):
    """A persisted, code-addressable pick list document (spec §4.14).

    Each printed sheet carries a unique ``code`` (and QR); scanning it must
    resurface this exact record, so a PickList is stored, not a throwaway PDF.
    """

    code = models.CharField(
        "kode (gammel)", max_length=24, unique=True, blank=True,
        help_text="Tidligere præfiks-kode; bevares for bagudkompatibilitet.",
    )
    number = models.PositiveBigIntegerField(
        "stregkode", null=True, blank=True, unique=True,
        help_text="Numerisk kode (Code128); genereres automatisk.",
    )
    kind = models.CharField("art", max_length=20, choices=PickListKind.choices)
    title = models.CharField("titel", max_length=200)
    status = models.CharField(
        "status", max_length=12, choices=PickListStatus.choices,
        default=PickListStatus.DRAFT,
    )
    linked_container = models.ForeignKey(
        "containers.Container",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="picklists",
        verbose_name="kasse",
    )
    linked_loan = models.ForeignKey(
        "loans.Loan",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="picklists",
        verbose_name="udlejning",
    )
    created_at = models.DateTimeField("oprettet", auto_now_add=True)
    created_by = models.CharField("oprettet af", max_length=150, blank=True)

    class Meta:
        verbose_name = "plukliste"
        verbose_name_plural = "pluklister"
        ordering = ["-id"]

    def __str__(self):
        return f"{self.code} – {self.title}"

    def get_absolute_url(self):
        return f"/picklists/{self.pk}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = codes.next_picklist_code()
        if self.number is None:
            self.number = codes.next_number("picklist")
        super().save(*args, **kwargs)


class PickListLine(models.Model):
    """A line on a PickList: a type+qty, a specific unit, or a container (spec §4.14)."""

    picklist = models.ForeignKey(
        PickList, on_delete=models.CASCADE, related_name="lines", verbose_name="plukliste"
    )
    asset_type = models.ForeignKey(
        "assets.AssetType",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="picklist_lines",
        verbose_name="type",
    )
    asset = models.ForeignKey(
        "assets.Asset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="picklist_lines",
        verbose_name="enhed",
    )
    container = models.ForeignKey(
        "containers.Container",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="picklist_lines",
        verbose_name="kasse",
    )
    quantity = models.PositiveIntegerField("antal", default=1)
    picked = models.BooleanField("plukket", default=False)

    class Meta:
        verbose_name = "pluklinje"
        verbose_name_plural = "pluklinjer"

    def __str__(self):
        target = self.asset or self.container or self.asset_type
        return f"{self.picklist.code}: {self.quantity}× {target}"
