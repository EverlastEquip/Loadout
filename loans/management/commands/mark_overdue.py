"""Flag out loans past their due date as overdue (spec §6).

Overdue is derived (Loan.is_overdue) rather than requiring a scheduler, but
this command persists it to the ``status`` field so reports/filters stay
simple. Run it from cron or manually as needed.
"""

from django.core.management.base import BaseCommand

from loans.services import mark_overdue_loans


class Command(BaseCommand):
    help = "Marker udleverede udlejninger som overskredne, hvis de er forfaldne."

    def handle(self, *args, **options):
        count = mark_overdue_loans()
        self.stdout.write(self.style.SUCCESS(f"Markerede {count} udlejning(er) som overskredne."))
