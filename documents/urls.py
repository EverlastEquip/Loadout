from django.urls import path

from documents import views

app_name = "documents"

urlpatterns = [
    path("picklists/<int:pk>/", views.picklist_detail, name="picklist_detail"),
    path("picklists/<int:pk>/pdf/", views.picklist_pdf, name="picklist_pdf"),
    path("containers/<int:pk>/content.pdf", views.container_content_pdf, name="container_content_pdf"),
    path("containers/<int:pk>/packlist/", views.container_packlist_create, name="container_packlist_create"),
    path("loans/<int:pk>/picklist/", views.loan_picklist_create, name="loan_picklist_create"),
    path("labels/asset/<int:pk>/", views.asset_label_pdf, name="asset_label_pdf"),
    path("labels/container/<int:pk>/", views.container_label_pdf, name="container_label_pdf"),
    # CSV exports (spec §8)
    path("export/assets.csv", views.export_assets_csv, name="export_assets_csv"),
    path("export/asset-types.csv", views.export_asset_types_csv, name="export_asset_types_csv"),
    path("export/containers.csv", views.export_containers_csv, name="export_containers_csv"),
    path("export/loans.csv", views.export_loans_csv, name="export_loans_csv"),
]
