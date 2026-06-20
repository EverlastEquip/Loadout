"""SQLite connection tuning for Loadout.

Enables WAL mode and a few companion pragmas on every new SQLite connection
(spec §9). WAL gives much better read/write concurrency than the default
rollback journal, which matters once the app, the admin, and background
management commands touch the file at once.

The pragmas are applied via the ``connection_created`` signal, wired up in
:class:`core.apps.CoreConfig`.
"""

from django.db.backends.signals import connection_created


def activate_sqlite_pragmas(sender, connection, **kwargs):
    """Apply WAL and friends to a freshly opened SQLite connection."""
    if connection.vendor != "sqlite":
        return
    cursor = connection.cursor()
    # WAL: concurrent readers while a writer is active.
    cursor.execute("PRAGMA journal_mode=WAL;")
    # NORMAL is the safe-with-WAL durability level; faster than FULL.
    cursor.execute("PRAGMA synchronous=NORMAL;")
    # Enforce foreign keys (off by default in SQLite).
    cursor.execute("PRAGMA foreign_keys=ON;")
    # Wait instead of failing immediately if the file is briefly locked.
    cursor.execute("PRAGMA busy_timeout=5000;")


def register():
    """Connect the pragma handler to the connection_created signal."""
    connection_created.connect(
        activate_sqlite_pragmas,
        dispatch_uid="core.db.activate_sqlite_pragmas",
    )
