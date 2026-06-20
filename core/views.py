from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render

from core.resolver import resolve_code


@login_required
def home(request):
    """Landing page. Login is required everywhere (spec §9)."""
    return render(request, "core/home.html")


@login_required
def resolve(request, code):
    """Resolve a scanned/looked-up code to its item (spec §5.10).

    This is the target of every QR code: it redirects to the matching Asset /
    Container / Loan / PickList detail page.
    """
    obj = resolve_code(code)
    if obj is None:
        raise Http404(f"Ukendt kode: {code}")
    return redirect(obj.get_absolute_url())
