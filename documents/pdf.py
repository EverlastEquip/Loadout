"""WeasyPrint HTML->PDF rendering (spec §7.1, §7.2).

WeasyPrint needs native libraries (Pango/Cairo/GDK-Pixbuf) that are present in
the Docker image and CI but awkward on Windows. We therefore import it lazily,
so this module stays importable everywhere and only rendering needs the libs.
``weasyprint_available()`` lets tests skip the render path off-Docker.
"""

from functools import lru_cache


@lru_cache(maxsize=1)
def weasyprint_available():
    """True if WeasyPrint and its native libraries can be loaded."""
    try:
        import weasyprint  # noqa: F401
    except (ImportError, OSError):
        return False
    return True


def render_pdf(html_string, *, base_url=None):
    """Render an HTML string to PDF bytes via WeasyPrint."""
    from weasyprint import HTML

    return HTML(string=html_string, base_url=base_url).write_pdf()
