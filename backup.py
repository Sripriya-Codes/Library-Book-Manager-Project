import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import delete, select, text

from database import IS_POSTGRES, get_session
from models import Book, Setting, Student, Transaction

BACKUP_DIR = Path(__file__).parent / "backups"

# Order matters because of foreign keys (students and books before transactions)
TABLES = [
    ("students", Student),
    ("books", Book),
    ("settings", Setting),
    ("transactions", Transaction),
]


def _serialize(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def _deserialize(model, row: dict) -> dict:
    out = {}
    for col in model.__table__.columns:
        if col.name not in row:
            continue
        value = row[col.name]
        if value is not None:
            try:
                py_type = col.type.python_type
            except NotImplementedError:
                py_type = None
            if py_type is datetime:
                value = datetime.fromisoformat(value)
            elif py_type is date:
                value = date.fromisoformat(value)
            elif py_type is Decimal:
                value = Decimal(str(value))
        out[col.name] = value
    return out


def create_backup(prefix="backup") -> Path:
    """Writes all library data to a timestamped JSON file."""
    BACKUP_DIR.mkdir(exist_ok=True)
    data = {
        "app": "booknest-library",
        "version": 1,
        "created": datetime.now().isoformat(timespec="seconds"),
        "tables": {},
    }
    with get_session() as db:
        for name, model in TABLES:
            data["tables"][name] = [
                {c.name: _serialize(getattr(obj, c.name)) for c in model.__table__.columns}
                for obj in db.scalars(select(model))
            ]
    path = BACKUP_DIR / f"{prefix}_{datetime.now():%Y%m%d_%H%M%S}.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def list_backups():
    """Backup file names, newest first."""
    if not BACKUP_DIR.exists():
        return []
    files = sorted(BACKUP_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [p.name for p in files]


def backup_info(filename):
    """Returns (created, {table: row_count}) or None if the file is not a valid backup."""
    try:
        data = json.loads((BACKUP_DIR / Path(filename).name).read_text(encoding="utf-8"))
        if data.get("app") != "booknest-library":
            return None
        return data.get("created", "?"), {k: len(v) for k, v in data["tables"].items()}
    except Exception:
        return None


def restore_backup(filename):
    """Replaces the library data with the contents of a backup file.
    A safety backup of the CURRENT data is always made first, and everything runs in
    one database transaction, so a failed restore changes nothing. Returns (ok, message)."""
    path = BACKUP_DIR / Path(filename).name
    if not path.exists():
        return False, "Backup file not found."
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("app") != "booknest-library":
            raise ValueError("wrong file")
        tables = data["tables"]
    except Exception:
        return False, "This file is not a valid BookNest backup."

    try:
        safety = create_backup("before_restore")
        with get_session() as db:
            db.execute(delete(Transaction))
            db.execute(delete(Book))
            db.execute(delete(Student))
            db.execute(delete(Setting))
            for name, model in TABLES:
                for row in tables.get(name, []):
                    db.add(model(**_deserialize(model, row)))
                db.flush()
            if IS_POSTGRES:
                # Keep the auto-numbering ahead of the restored ids
                for table in ("lib_students", "lib_books", "lib_transactions"):
                    db.execute(text(
                        f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {table}), 0) + 1, false)"
                    ))
        return True, f"Restore complete. Your previous data was saved as {safety.name}."
    except Exception as exc:
        return False, f"Restore failed, no changes were made: {exc}"