from django.urls import path

from locations import views

app_name = "locations"

urlpatterns = [
    path("locations/", views.location_list, name="location_list"),
    path("locations/<int:pk>/", views.location_detail, name="location_detail"),
]
