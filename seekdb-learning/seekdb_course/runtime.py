"""Only this module owns the local engine lifecycle; it never opens a TCP port."""

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import tempfile

import pylibseekdb
import pymysql

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / ".data"


@dataclass
class LabDatabase:
    directory: Path
    instance: object

    @contextmanager
    def connection(self):
        # PyMySQL adds parameterized SQL to the low-level runtime's lifecycle API.
        connection = pymysql.connect(
            database="test",
            charset="utf8mb4",
            autocommit=True,
            **self.instance.connection_options(),
        )
        try:
            yield connection
        finally:
            # Close all clients BEFORE releasing the engine lifecycle handle.
            connection.close()


@contextmanager
def open_lab(label: str, *, directory: Path | None = None):
    """Create an isolated directory, or reopen this course's own existing data."""
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    if directory is None:
        directory = Path(tempfile.mkdtemp(prefix=f"{label}-", dir=DATA_ROOT))
    directory = directory.resolve()
    if not directory.is_relative_to(DATA_ROOT.resolve()) or directory == DATA_ROOT.resolve():
        raise ValueError("Only a child directory of this course's .data may be opened.")
    instance = pylibseekdb.open(db_dir=str(directory))
    try:
        yield LabDatabase(directory, instance)
    finally:
        instance.close()
