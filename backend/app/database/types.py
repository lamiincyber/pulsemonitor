from enum import Enum as PyEnum

from sqlalchemy import Enum


def string_enum(enum_cls: type[PyEnum]) -> Enum:
    """Store a Python enum as VARCHAR + CHECK constraint (simpler migrations than native enums)."""
    return Enum(
        enum_cls,
        native_enum=False,
        length=32,
        values_callable=lambda members: [m.value for m in members],
        validate_strings=True,
    )
