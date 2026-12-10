"""Theo's own databases: where their tables are defined (the .sql files here) and how each is
opened. Queries on them live with the feature that owns the table."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=None)
def schema(name: str) -> str:
    """The SQL that makes a database's tables: app, usage or llm_cache."""
    return (Path(__file__).parent / f"{name}.sql").read_text(encoding="utf-8")
