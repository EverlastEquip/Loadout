"""API URL configuration (MS9.5)."""

from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from api import auth, views

router = DefaultRouter()
router.register("categories", views.CategoryViewSet, basename="category")
router.register("asset-types", views.AssetTypeViewSet, basename="asset-type")
router.register("assets", views.AssetViewSet, basename="asset")
router.register("containers", views.ContainerViewSet, basename="container")
router.register("packlist-items", views.PackListItemViewSet, basename="packlist-item")
router.register("locations", views.LocationViewSet, basename="location")
router.register("spots", views.SpotViewSet, basename="spot")
router.register("loans", views.LoanViewSet, basename="loan")
router.register("fault-reports", views.FaultReportViewSet, basename="fault-report")
router.register("service-records", views.ServiceRecordViewSet, basename="service-record")
router.register("customers", views.CustomerViewSet, basename="customer")
router.register("custom-fields", views.CustomFieldDefinitionViewSet, basename="custom-field")
router.register("pick-lists", views.PickListViewSet, basename="pick-list")

urlpatterns = [
    path("auth/me/", auth.me, name="api-auth-me"),
    path("auth/login/", auth.login_view, name="api-auth-login"),
    path("auth/logout/", auth.logout_view, name="api-auth-logout"),
    path("resolve/<str:code>/", views.resolve_view, name="api-resolve"),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "schema/swagger/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]

urlpatterns += router.urls
