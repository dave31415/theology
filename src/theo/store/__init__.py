"""Theo's own databases (four SQLite files in its data folder) as objects.

    app = AppDb(settings.data)
    def username_of(app: AppDb, user_id): ...

Modules: database (the Database class: one file, its tables, connect()), databases (Theo's four:
AppDb, UsageDb, CacheDb, JournalDb). The tables themselves are the .sql files here; the queries live with the feature that owns each table."""

from theo.store.database import Database
from theo.store.databases import AppDb, CacheDb, JournalDb, UsageDb

__all__ = ["AppDb", "CacheDb", "Database", "JournalDb", "UsageDb"]
