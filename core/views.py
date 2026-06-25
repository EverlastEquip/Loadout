from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import redirect

from core.resolver import resolve_code


@login_required
def resolve(request, code):
    """Resolve a scanned/looked-up code to its item (spec §5.10).

    Redirects into the SPA deep link for the matching Asset / Container /
    Loan / PickList (this is the target of every QR code).
    """
    obj = resolve_code(code)
    if obj is None:
        raise Http404(f"Ukendt kode: {code}")
    return redirect(obj.get_absolute_url())


def spa(request):
    """Serve the built React SPA shell for any non-API/admin route (MS10).

    The shell is public; data still requires API session auth. In dev the SPA
    is served by Vite (:5173), so a built bundle may be absent here.
    """
    index = settings.FRONTEND_DIST / "index.html"
    if index.exists():
        return HttpResponse(index.read_text(encoding="utf-8"))
    return HttpResponse(
        "<!doctype html><html lang='da'><meta charset='utf-8'>"
        "<title>Loadout</title><h1>Loadout</h1>"
        "<p>SPA'en er ikke bygget. Kør frontenden med Vite på :5173, "
        "eller byg den med <code>npm run build</code>.</p></html>",
    )
