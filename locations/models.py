from django.db import models


class Location(models.Model):
    """Top-level storage area, e.g. "Værksted" (spec §4.5)."""

    name = models.CharField("navn", max_length=100, unique=True)
    description = models.TextField("beskrivelse", blank=True)

    class Meta:
        verbose_name = "lokation"
        verbose_name_plural = "lokationer"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Spot(models.Model):
    """Sub-position under a Location, e.g. "Reol 1 - Plads 1" (spec §4.6).

    Deliberately a flat two-level hierarchy (Location -> Spot); a ``parent``
    could be added later without reworking the model.
    """

    location = models.ForeignKey(
        Location, on_delete=models.CASCADE, related_name="spots", verbose_name="lokation"
    )
    name = models.CharField("navn", max_length=100)
    description = models.TextField("beskrivelse", blank=True)

    class Meta:
        verbose_name = "plads"
        verbose_name_plural = "pladser"
        ordering = ["location__name", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["location", "name"], name="unique_spot_per_location"
            )
        ]

    def __str__(self):
        return f"{self.location.name} – {self.name}"
