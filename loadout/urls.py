"""URL configuration for the Loadout project.

Server-side routes are limited to the admin, the API, the code resolver, and
static/media. Everything else falls through to the React SPA catch-all (MS10).
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path

from core import views as core_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("api.urls")),
    path("r/<str:code>/", core_views.resolve, name="resolve"),
]

# Serve uploaded media in development (Docker/WhiteNoise handle it otherwise).
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# SPA catch-all — must stay last so it only handles unmatched routes.
urlpatterns += [re_path(r"^.*$", core_views.spa, name="spa")]
