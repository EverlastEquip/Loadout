from django.db import models
from django.utils import timezone

from core import codes
from core.enums import LoanKind, LoanStatus


class Customer(models.Model):
    """Light customer record for rentals (spec §4.13); expanded in Phase 2."""

    name = models.CharField("navn", max_length=200)
    contact = models.CharField("kontakt", max_length=200, blank=True)
    notes = models.TextField("noter", blank=True)

    class Meta:
        verbose_name = "kunde"
        verbose_name_plural = "kunder"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Loan(models.Model):
    """A rental or internal checkout of assets/containers (spec §4.12)."""

    code = models.CharField(
        "kode (gammel)", max_length=24, unique=True, blank=True,
        help_text="Tidligere præfiks-kode; bevares for bagudkompatibilitet.",
    )
    number = models.PositiveBigIntegerField(
        "stregkode", null=True, blank=True, unique=True,
        help_text="Numerisk kode (Code128); genereres automatisk.",
    )
    kind = models.CharField("art", max_length=10, choices=LoanKind.choices)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="loans",
        verbose_name="kunde",
    )
    job_reference = models.CharField("jobreference", max_length=200, blank=True)
    checked_out_at = models.DateTimeField("udleveret", null=True, blank=True)
    due_at = models.DateTimeField("forventet retur", null=True, blank=True)
    returned_at = models.DateTimeField("returneret", null=True, blank=True)
    status = models.CharField(
        "status", max_length=10, choices=LoanStatus.choices, default=LoanStatus.RESERVED
    )
    notes = models.TextField("noter", blank=True)

    class Meta:
        verbose_name = "udlejning"
        verbose_name_plural = "udlejninger"
        ordering = ["-id"]

    def __str__(self):
        return self.code

    def get_absolute_url(self):
        return f"/loans/{self.pk}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = codes.next_loan_code()
        if self.number is None:
            self.number = codes.next_number("loan")
        super().save(*args, **kwargs)

    @property
    def is_overdue(self):
        """Derived: out past its due date and not yet returned.

        Overdue is computed on read rather than relying on a scheduler; a
        management command can also persist it to the ``status`` field.
        """
        return (
            self.status == LoanStatus.OUT
            and self.due_at is not None
            and self.returned_at is None
            and self.due_at < timezone.now()
        )


class LoanLine(models.Model):
    """A single asset or whole container on a Loan (spec §4.12)."""

    loan = models.ForeignKey(
        Loan, on_delete=models.CASCADE, related_name="lines", verbose_name="udlejning"
    )
    # A line is exactly one of: a type + quantity, a specific asset, or a
    # container (MS11 §4).
    asset_type = models.ForeignKey(
        "assets.AssetType",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="loan_lines",
        verbose_name="type",
    )
    quantity = models.PositiveIntegerField("antal", default=1)
    asset = models.ForeignKey(
        "assets.Asset",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="loan_lines",
        verbose_name="enhed",
    )
    container = models.ForeignKey(
        "containers.Container",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="loan_lines",
        verbose_name="kasse",
    )

    class Meta:
        verbose_name = "udlejningslinje"
        verbose_name_plural = "udlejningslinjer"
        constraints = [
            # Exactly one of: asset_type (+ qty), a specific asset, a container.
            models.CheckConstraint(
                name="loanline_one_target",
                condition=(
                    models.Q(asset_type__isnull=False, asset__isnull=True, container__isnull=True)
                    | models.Q(asset_type__isnull=True, asset__isnull=False, container__isnull=True)
                    | models.Q(asset_type__isnull=True, asset__isnull=True, container__isnull=False)
                ),
            ),
        ]

    def __str__(self):
        target = self.asset or self.container or self.asset_type
        return f"{self.loan.code}: {target}"


class LoanAllocation(models.Model):
    """A specific serialized unit allocated to a type+qty loan line (MS11 §4).

    Created at check-out so per-unit tracking is preserved even for type lines;
    the unit's status reverts at return while the allocation row stays as history.
    """

    loan_line = models.ForeignKey(
        LoanLine, on_delete=models.CASCADE, related_name="allocations", verbose_name="linje"
    )
    asset = models.ForeignKey(
        "assets.Asset",
        on_delete=models.PROTECT,
        related_name="loan_allocations",
        verbose_name="enhed",
    )

    class Meta:
        verbose_name = "udlejningsallokering"
        verbose_name_plural = "udlejningsallokeringer"

    def __str__(self):
        return f"{self.loan_line_id} -> {self.asset.number}"
