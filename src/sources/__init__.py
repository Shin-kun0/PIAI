"""External data sources package: SQLite pattern store and GitHub client."""

from src.sources.github_client import fetch_repo_context
from src.sources.sqlite_store import query_patterns

__all__ = ["query_patterns", "fetch_repo_context"]
