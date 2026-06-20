from django.urls import path

from containers import views

app_name = "containers"

urlpatterns = [
    path("containers/<int:pk>/", views.container_detail, name="container_detail"),
]
