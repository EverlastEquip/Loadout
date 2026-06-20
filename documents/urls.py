from django.urls import path

from documents import views

app_name = "documents"

urlpatterns = [
    path("picklists/<int:pk>/", views.picklist_detail, name="picklist_detail"),
]
