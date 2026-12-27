import atexit
import logging
import warnings
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import settings

# Outside the project on purpose: Postgres cannot start on Mac or Linux from a folder with a space
# in its path, and cloud sync tools such as OneDrive can damage a live database.
DATA_FOLDER = Path.home() / ".hashia"


@lru_cache
def built_in_server(folder: Path) -> str:
    """Start the built-in Postgres, used when DATABASE_URL is empty, and return its address."""
    try:
        import pixeltable_pgserver
    except ImportError as exc:
        raise RuntimeError(
            "Set DATABASE_URL, or install the built-in database: "
            "pip install -r requirements-local.txt"
        ) from exc
    logging.getLogger("pixeltable_pgserver").setLevel(logging.WARNING)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pixeltable_pgserver.get_server(folder).get_uri()


@lru_cache
def pool() -> ConnectionPool:
    url = settings.database_url or built_in_server(DATA_FOLDER)
    # prepare_threshold=None keeps this working behind Supabase's connection pooler.
    connections = ConnectionPool(
        url,
        min_size=1,
        max_size=5,
        timeout=15,
        check=ConnectionPool.check_connection,
        kwargs={"row_factory": dict_row, "prepare_threshold": None},
        open=True,
    )
    atexit.register(connections.close)
    return connections


@contextmanager
def connect():
    with pool().connection() as conn:
        yield conn


def init_schema() -> None:
    sql = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
    with connect() as conn:
        conn.execute(sql)
