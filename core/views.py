from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def home(request):
    """Landing page. Login is required everywhere (spec §9)."""
    return render(request, "core/home.html")
