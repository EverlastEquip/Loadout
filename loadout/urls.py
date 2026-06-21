"""URL configuration for the Loadout project."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("api.urls")),
    path("", include("core.urls")),
    path("", include("assets.urls")),
    path("", include("locations.urls")),
    path("", include("containers.urls")),
    path("", include("loans.urls")),
    path("", include("documents.urls")),
]

# Serve uploaded media in development (Docker uses the volume directly).
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
