from sqlalchemy.exc import IntegrityError

UNIQUE_VIOLATION = "23505"  # PostgreSQL SQLSTATE


def is_unique_violation(exc: IntegrityError) -> bool:
    """True when the IntegrityError comes from a UNIQUE constraint/index (not a CHECK or FK)."""
    return getattr(exc.orig, "sqlstate", None) == UNIQUE_VIOLATION
