from sqlalchemy.orm import Session


class Repository:
    """Repositories encapsulate queries; services never build SQL themselves."""

    def __init__(self, db: Session) -> None:
        self.db = db
