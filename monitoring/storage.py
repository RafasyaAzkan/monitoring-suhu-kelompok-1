from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3


WIB = timezone(timedelta(hours=7), 'WIB')
SCHEMA = Path(__file__).with_name('schema.sql')


def timestamp() -> str:
    return datetime.now(WIB).isoformat(timespec='milliseconds')


def connect(path: Path, *, read_only: bool = False) -> sqlite3.Connection:
    location = path.resolve().as_uri() + '?mode=ro' if read_only else path
    connection = sqlite3.connect(location, uri=read_only, timeout=5, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys = ON')
    if read_only:
        connection.execute('PRAGMA query_only = ON')
    return connection


def initialize(path: Path) -> None:
    with closing(connect(path)) as connection:
        connection.execute('PRAGMA journal_mode = WAL')
        connection.executescript(SCHEMA.read_text(encoding='utf-8'))


@contextmanager
def transaction(path: Path):
    with closing(connect(path)) as connection:
        connection.execute('BEGIN IMMEDIATE')
        try:
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise


def history_loaded(connection: sqlite3.Connection) -> bool:
    """Baris lama pada batch_files juga menandakan impor awal sudah berhasil."""
    return connection.execute('SELECT 1 FROM batch_files LIMIT 1').fetchone() is not None
