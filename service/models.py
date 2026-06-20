from django.db import models

from core.enums import FaultSeverity, FaultStatus, ServiceRecordType, Status


class ServiceRecord(models.Model):
    """A maintenance/repair/inspection log entry on an Asset (spec §4.10)."""

    asset = models.ForeignKey(
        "assets.Asset",
        on_delete=models.CASCADE,
        related_name="service_records",
        verbose_name="enhed",
    )
    date = models.DateField("dato")
    record_type = models.CharField(
        "art", max_length=12, choices=ServiceRecordType.choices
    )
    description = models.TextField("beskrivelse")
    performed_by = models.CharField("udført af", max_length=150)
    cost = models.DecimalField(
        "omkostning", max_digits=10, decimal_places=2, null=True, blank=True
    )

    class Meta:
        verbose_name = "servicepost"
        verbose_name_plural = "servicehistorik"
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"{self.asset.asset_tag} – {self.get_record_type_display()} ({self.date})"


class FaultReport(models.Model):
    """A reported fault on an Asset (spec §4.11).

    Reporting sets the Asset to ``faulty``; resolving can return it to
    ``available`` (or ``in_service`` if it went to repair). The transitions
    themselves are implemented in milestone 4.
    """

    asset = models.ForeignKey(
        "assets.Asset",
        on_delete=models.CASCADE,
        related_name="fault_reports",
        verbose_name="enhed",
    )
    reported_at = models.DateTimeField("meldt", auto_now_add=True)
    reported_by = models.CharField("meldt af", max_length=150)
    description = models.TextField("beskrivelse")
    severity = models.CharField(
        "alvorlighed", max_length=10, choices=FaultSeverity.choices,
        default=FaultSeverity.MEDIUM,
    )
    status = models.CharField(
        "status", max_length=12, choices=FaultStatus.choices, default=FaultStatus.OPEN
    )
    resolved_at = models.DateTimeField("løst", null=True, blank=True)
    resolution = models.TextField("løsning", blank=True)

    class Meta:
        verbose_name = "fejlmelding"
        verbose_name_plural = "fejlmeldinger"
        ordering = ["-reported_at"]

    def __str__(self):
        return f"{self.asset.asset_tag} – {self.get_severity_display()} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        # Reporting a fault sets the asset to faulty (spec §4.11). Only on
        # creation of an open report, and never for a retired asset.
        is_new = self._state.adding
        super().save(*args, **kwargs)
        if is_new and self.status in (FaultStatus.OPEN, FaultStatus.IN_PROGRESS):
            asset = self.asset
            if asset.status not in (Status.FAULTY, Status.RETIRED):
                asset.status = Status.FAULTY
                asset.save(update_fields=["status", "updated_at"])

    def resolve(self, *, resolution="", return_to=Status.AVAILABLE):
        """Resolve this fault, returning the asset when appropriate."""
        from service.services import resolve_fault

        return resolve_fault(self, resolution=resolution, return_to=return_to)
