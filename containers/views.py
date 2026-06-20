from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from containers.models import Container
from containers.services import compare_packlist
from core.qr import make_qr_svg


@login_required
def container_detail(request, pk):
    """A container: its current contents and PackList comparison (spec §5.5)."""
    container = get_object_or_404(Container, pk=pk)
    contents = container.assets.select_related("asset_type").order_by("asset_tag")
    return render(
        request,
        "containers/container_detail.html",
        {
            "container": container,
            "contents": contents,
            "comparison": compare_packlist(container),
            "qr_svg": make_qr_svg(container.code),
        },
    )
