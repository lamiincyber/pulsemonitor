"""Copy one account (user, services, history, incidents, notifications) to another database.

    python -m app.transfer --email voce@empresa.com --clipboard [--without-demo]
    TARGET_DATABASE_URL=... python -m app.transfer --email voce@empresa.com

Source: DATABASE_URL from backend/.env (your local database).
Target: TARGET_DATABASE_URL (e.g. the Neon database used on Vercel): a URL or a whole pasted
``.env`` block, such as Neon's "Copy Snippet". It is never printed.

Safe by design: the target only receives INSERTs (``ON CONFLICT DO NOTHING``). Nothing is
updated or deleted in either database, so running it twice changes nothing the second time.
The password hash is copied as is, so the account keeps the same password.
"""

import argparse
import os
import subprocess
import sys
from collections.abc import Iterable, Sequence
from typing import Any

from sqlalchemy import Engine, create_engine, select, text
from sqlalchemy.dialects.postgresql import insert

from app.core.config import get_settings
from app.models import Incident, MonitoredService, MonitoringCheck, Notification, User

CHUNK = 1000


class TransferError(Exception):
    pass


def _engine(url: str) -> Engine:
    return create_engine(
        _normalize(url), pool_pre_ping=True, connect_args={"options": "-c timezone=utc"}
    )


def _normalize(url: str) -> str:
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


def _target_url(raw: str) -> str:
    """Accept a bare URL or a pasted ``.env`` block (e.g. Neon's "Copy Snippet")."""
    raw = raw.strip()
    if "\n" not in raw and not raw.split("=", 1)[0].isupper():
        return raw
    values = {}
    for line in raw.splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and not key.startswith("#"):
            values[key.strip()] = value.strip().strip("'\"")
    # The direct (unpooled) connection suits a bulk copy best.
    for key in ("DATABASE_URL_UNPOOLED", "POSTGRES_URL_NON_POOLING", "DATABASE_URL"):
        if values.get(key):
            return values[key]
    return ""


def _looks_like_postgres(url: str) -> bool:
    return url.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")) and (
        "*" not in url
    )


def _revision(engine: Engine) -> str | None:
    with engine.connect() as conn:
        return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()


def _rows(conn, stmt) -> list[dict[str, Any]]:
    return [dict(r._mapping) for r in conn.execute(stmt)]


def _chunks(items: Sequence[dict[str, Any]]) -> Iterable[Sequence[dict[str, Any]]]:
    for start in range(0, len(items), CHUNK):
        yield items[start : start + CHUNK]


def _insert(conn, table, rows: list[dict[str, Any]], returning=None) -> list[Any]:
    inserted: list[Any] = []
    for chunk in _chunks(rows):
        stmt = insert(table).values(list(chunk)).on_conflict_do_nothing()
        if returning is not None:
            inserted += conn.execute(stmt.returning(returning)).scalars().all()
        else:
            conn.execute(stmt)
    return inserted


def transfer(source: Engine, target: Engine, email: str, *, with_demo: bool) -> dict[str, int]:
    if (src_rev := _revision(source)) != (dst_rev := _revision(target)):
        raise TransferError(
            f"Os bancos estão em versões diferentes do esquema ({src_rev} x {dst_rev}). "
            "Publique a versão mais recente antes de copiar."
        )

    users, services_t = User.__table__, MonitoredService.__table__
    checks_t, incidents_t = MonitoringCheck.__table__, Incident.__table__
    notifications_t = Notification.__table__

    with source.connect() as src:
        found = _rows(src, select(users).where(users.c.email == email.strip().lower()))
        if not found:
            raise TransferError(f"Conta {email} não encontrada no banco local.")
        user = found[0]
        query = select(services_t).where(services_t.c.owner_id == user["id"])
        if not with_demo:
            query = query.where(services_t.c.is_demo.is_(False))
        services = _rows(src, query)
        service_ids = [s["id"] for s in services]
        incidents = _rows(src, select(incidents_t).where(incidents_t.c.service_id.in_(service_ids)))
        notifications = [
            n
            for n in _rows(
                src, select(notifications_t).where(notifications_t.c.user_id == user["id"])
            )
            if n["service_id"] is None or n["service_id"] in service_ids
        ]

    counts = {"conta": 0, "serviços": 0, "verificações": 0, "incidentes": 0, "notificações": 0}
    with target.begin() as dst:
        existing = dst.execute(select(users.c.id).where(users.c.email == user["email"])).scalar()
        if existing is not None and existing != user["id"]:
            raise TransferError(
                f"Já existe outra conta {user['email']} no banco de destino (criada pelo site). "
                "Nada foi alterado."
            )
        counts["conta"] = len(_insert(dst, users, [user], returning=users.c.id))
        new_services = set(_insert(dst, services_t, services, returning=services_t.c.id))
        counts["serviços"] = len(new_services)
        counts["incidentes"] = len(_insert(dst, incidents_t, incidents, returning=incidents_t.c.id))
        counts["notificações"] = len(
            _insert(dst, notifications_t, notifications, returning=notifications_t.c.id)
        )
        # Check ids are a sequence: let the target number them. Only services that were
        # inserted now get their history, so a second run never duplicates checks.
        with source.connect() as src:
            for service_id in new_services:
                history = _rows(src, select(checks_t).where(checks_t.c.service_id == service_id))
                for row in history:
                    row.pop("id")
                _insert(dst, checks_t, history)
                counts["verificações"] += len(history)
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.transfer", description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument(
        "--without-demo", action="store_true", help="não copia os serviços demonstrativos"
    )
    parser.add_argument(
        "--clipboard",
        action="store_true",
        help="espera você copiar o bloco .env do Neon e lê da área de transferência (macOS)",
    )
    args = parser.parse_args(argv)

    if args.clipboard:
        input(
            "1. No Neon (Vercel → Storage → banco → aba .env.local), clique em 'Show secret'\n"
            "   e depois em 'Copy Snippet'.\n"
            "2. Volte aqui e aperte Enter. "
        )
        raw = subprocess.run(
            ["/usr/bin/pbpaste"], capture_output=True, text=True, check=False
        ).stdout
    else:
        raw = os.environ.get("TARGET_DATABASE_URL", "")
    target_url = _target_url(raw)
    if not _looks_like_postgres(target_url):
        hint = (
            " Os valores vieram mascarados (*****): clique em 'Show secret' antes de copiar."
            if "*" in raw
            else ""
        )
        print(
            "O que foi copiado não contém um endereço PostgreSQL válido "
            f"(DATABASE_URL_UNPOOLED ou DATABASE_URL).{hint} Nada foi alterado.",
            file=sys.stderr,
        )
        return 2
    source_url = get_settings().database_url
    if _normalize(target_url) == _normalize(source_url):
        print("O destino é o mesmo banco de origem. Nada a fazer.", file=sys.stderr)
        return 2

    try:
        counts = transfer(
            _engine(source_url), _engine(target_url), args.email, with_demo=not args.without_demo
        )
    except TransferError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    print(f"Cópia de {args.email} concluída (só inserções):")
    for name, value in counts.items():
        print(f"  {name:<14} {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
