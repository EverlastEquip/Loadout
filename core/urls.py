from django.urls import path

from core import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    # Resolver target for QR scans / manual code lookup (spec §5.10).
    path("r/<str:code>/", views.resolve, name="resolve"),
]
