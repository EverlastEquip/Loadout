from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from locations.models import Location


@login_required
def location_list(request):
    """All storage locations (spec §4.5)."""
    locations = Location.objects.prefetch_related("spots", "assets", "containers")
    return render(request, "locations/location_list.html", {"locations": locations})


@login_required
def location_detail(request, pk):
    """A location with its spots, the units stored there, and its containers."""
    location = get_object_or_404(Location, pk=pk)
    return render(
        request,
        "locations/location_detail.html",
        {
            "location": location,
            "spots": location.spots.all(),
            "assets": location.assets.select_related("asset_type", "spot").order_by(
                "asset_tag"
            ),
            "containers": location.containers.order_by("code"),
        },
    )
