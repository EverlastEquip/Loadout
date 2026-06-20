from django.db import models


class CodeSequence(models.Model):
    """A monotonic counter backing the prefixed code scheme (spec §7.3).

    One row per code namespace, e.g. ``AST`` (continuous) or ``LOAN-2026``
    (year-scoped). The value only ever increases, so codes are never reused
    even when the referencing row is deleted.
    """

    key = models.CharField(max_length=32, unique=True)
    value = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Kodesekvens"
        verbose_name_plural = "Kodesekvenser"

    def __str__(self):
        return f"{self.key}={self.value}"
