"""API URL configuration (MS9.5).

ViewSets are registered on the router in sub-milestone 2; this sub-milestone
establishes auth, the schema, and the /api/ mount point.
"""

from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from api import auth

router = DefaultRouter()
# router.register(...) entries are added in sub-milestone 2.

urlpatterns = [
    path("auth/me/", auth.me, name="api-auth-me"),
    path("auth/login/", auth.login_view, name="api-auth-login"),
    path("auth/logout/", auth.logout_view, name="api-auth-logout"),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "schema/swagger/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]

urlpatterns += router.urls
