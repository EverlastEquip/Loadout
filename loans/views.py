from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from loans.models import Loan
from loans.services import affected_items


@login_required
def loan_list(request):
    """All loans, newest first, with overdue highlighting (spec §5.6)."""
    loans = Loan.objects.select_related("customer").prefetch_related("lines")
    return render(request, "loans/loan_list.html", {"loans": loans})


@login_required
def loan_detail(request, pk):
    """A loan with its lines and the assets/containers it affects."""
    loan = get_object_or_404(Loan.objects.select_related("customer"), pk=pk)
    assets, containers = affected_items(loan)
    return render(
        request,
        "loans/loan_detail.html",
        {"loan": loan, "assets": assets, "containers": containers},
    )
