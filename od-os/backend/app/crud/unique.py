"""Stops the same record being entered twice under one parent."""
from fastapi import HTTPException


def norm(value) -> str:
    """Comparison form: ignores case and extra spaces."""
    return " ".join(str(value or "").split()).casefold()


def ensure_unique(db, model, values: dict, message: str, current=None):
    """`values` maps column name -> value. Text is compared loosely, ids exactly.

    With `current` (an update), an unchanged record is always allowed, so older
    duplicates can still be edited.
    """
    def key(get):
        return tuple(norm(get(c)) if c.endswith(("name", "address", "label")) else get(c) for c in values)

    wanted = key(values.get)
    if current is not None and key(lambda c: getattr(current, c)) == wanted:
        return
    query = db.query(model)
    for column, value in values.items():
        if column.endswith("_id"):
            query = query.filter(getattr(model, column) == value)
    for row in query:
        if (current is None or row.id != current.id) and key(lambda c: getattr(row, c)) == wanted:
            raise HTTPException(status_code=409, detail=message)
