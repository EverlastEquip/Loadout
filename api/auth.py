"""Session-auth endpoints for the SPA (MS9.5 §3).

Same-origin session auth + Django CSRF (no JWT). ``me`` is decorated with
``ensure_csrf_cookie`` so the SPA receives the CSRF cookie on load — even when
it returns 403 for an anonymous visitor — ready for the login POST.
"""

from django.contrib.auth import authenticate, login, logout
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response


def _user_payload(user):
    return {
        "id": user.id,
        "username": user.get_username(),
        "is_staff": user.is_staff,
    }


@extend_schema(responses=OpenApiTypes.OBJECT)
@ensure_csrf_cookie
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me(request):
    """Current user, or 403 if not logged in (sets the CSRF cookie)."""
    return Response(_user_payload(request.user))


@extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    """Log in with username/password; establishes the session."""
    user = authenticate(
        request,
        username=request.data.get("username"),
        password=request.data.get("password"),
    )
    if user is None:
        return Response(
            {"detail": "Ugyldigt brugernavn eller adgangskode."}, status=400
        )
    login(request, user)
    return Response(_user_payload(user))


@extend_schema(request=None, responses=OpenApiTypes.OBJECT)
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    """Clear the session."""
    logout(request)
    return Response(status=204)
