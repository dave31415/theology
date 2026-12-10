"""Theo's own databases (three SQLite files in its data folder) as objects.

    dbs = open_databases(settings.data)      # dbs.app, dbs.usage, dbs.cache
    def username_of(app: AppDb, user_id): ...

Modules: database (the Database class: one file, its tables, connect()), databases (Theo's three,
and open_databases). The tables themselves are the .sql files here; the queries live with the
feature that owns each table."""

from theo.store.database import Database
from theo.store.databases import AppDb, CacheDb, Databases, UsageDb, open_databases

__all__ = ["AppDb", "CacheDb", "Database", "Databases", "UsageDb", "open_databases"]
