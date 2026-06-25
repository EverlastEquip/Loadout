"""Milestone 1 tests: the skeleton boots, WAL is enabled, auth is enforced."""

import sqlite3

import pytest
from django.conf import settings
from django.db.backends.signals import connection_created

from core.db import activate_sqlite_pragmas


def test_settings_are_env_driven():
    """Core env-configurable settings exist with their expected shape."""
    assert "core" in settings.INSTALLED_APPS
    assert settings.TIME_ZONE == "Europe/Copenhagen"
    assert settings.USE_TZ is True
    # SQLite, with media under the single DATA_DIR (one Docker volume).
    # (The DB NAME is swapped to in-memory by the test runner, so we assert
    # on the engine and on MEDIA_ROOT, which is not swapped.)
    assert settings.DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3"
    assert str(settings.DATA_DIR) in str(settings.MEDIA_ROOT)


class _FileConnection:
    """Minimal stand-in matching what activate_sqlite_pragmas touches."""

    vendor = "sqlite"

    def __init__(self, raw):
        self._raw = raw

    def cursor(self):
        return self._raw.cursor()


def test_pragma_handler_enables_wal_on_file_db(tmp_path):
    """Our handler turns on WAL + foreign keys against a real file DB.

    The test database itself is in-memory (journal_mode can't be WAL there),
    so we exercise the handler directly against a file-backed connection.
    """
    raw = sqlite3.connect(tmp_path / "probe.sqlite3")
    try:
        activate_sqlite_pragmas(sender=None, connection=_FileConnection(raw))
        assert raw.execute("PRAGMA journal_mode;").fetchone()[0] == "wal"
        assert raw.execute("PRAGMA foreign_keys;").fetchone()[0] == 1
    finally:
        raw.close()


def test_pragma_handler_is_registered():
    """The WAL handler is connected to the connection_created signal."""
    uids = [key[0] for (key, *_rest) in connection_created.receivers]
    assert "core.db.activate_sqlite_pragmas" in uids


def test_pragma_handler_ignores_non_sqlite():
    """Non-SQLite connections are left untouched (no cursor calls)."""

    class _Other:
        vendor = "postgresql"

        def cursor(self):  # pragma: no cover - must never be called
            raise AssertionError("cursor() should not be called for non-sqlite")

    # Should simply return without raising.
    activate_sqlite_pragmas(sender=None, connection=_Other())


@pytest.mark.django_db
def test_spa_shell_served_at_root(client):
    """The SPA shell is public (data still needs API auth); MS10 catch-all."""
    response = client.get("/")
    assert response.status_code == 200
    assert "Loadout" in response.content.decode()


@pytest.mark.django_db
def test_spa_catch_all_for_unknown_routes(client):
    """Any non-API/admin route falls through to the SPA, not a 404."""
    assert client.get("/loans/42").status_code == 200
