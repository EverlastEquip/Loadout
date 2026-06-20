from django.urls import path

from assets import views

app_name = "assets"

urlpatterns = [
    path("inventory/", views.inventory, name="inventory"),
    path("types/<int:pk>/", views.assettype_detail, name="assettype_detail"),
    path("assets/<int:pk>/", views.asset_detail, name="asset_detail"),
]
