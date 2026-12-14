"""Command line for demo data.

    python -m app.demo status --email voce@empresa.com
    python -m app.demo add    --email voce@empresa.com
    python -m app.demo reset  --email voce@empresa.com   # remove + add (history ends "now")
    python -m app.demo remove --email voce@empresa.com   # asks for confirmation; --yes skips

Run from ``backend/`` with the project's virtualenv. Uses DATABASE_URL from backend/.env.
"""

import argparse
import sys

from app.core.cache import invalidate_public_status
from app.database.session import SessionLocal
from app.demo import seed


def _print_summary(title: str, data: seed.DemoSummary) -> None:
    print(title)
    print(f"  serviços demo:        {data.services}")
    if data.by_status:
        labels = {
            "up": "online",
            "down": "offline",
            "degraded": "instável",
            "paused": "pausado",
            "pending": "pendente",
        }
        status = ", ".join(f"{labels.get(k, k)}: {v}" for k, v in sorted(data.by_status.items()))
        print(f"  por status:           {status}")
    print(f"  verificações:         {data.checks}")
    print(f"  incidentes:           {data.incidents} ({data.open_incidents} abertos)")
    print(f"  notificações:         {data.notifications}")
    for warning in data.warnings:
        print(f"  aviso: {warning}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.demo",
        description="Insere ou remove os dados demonstrativos (marcados com is_demo).",
    )
    parser.add_argument("command", choices=["status", "add", "remove", "reset"])
    parser.add_argument("--email", required=True, help="conta que recebe os dados demo")
    parser.add_argument("--yes", action="store_true", help="não pedir confirmação ao remover")
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        try:
            owner = seed.find_user(db, args.email)
            current = seed.summary(db, owner)

            if args.command == "status":
                _print_summary(f"Dados demo de {owner.email}:", current)
                return 0

            if args.command in {"remove", "reset"} and current.services:
                _print_summary(f"Será APAGADO (somente dados demo de {owner.email}):", current)
                if not args.yes:
                    answer = input("Digite 'sim' para confirmar: ").strip().lower()
                    if answer != "sim":
                        print("Cancelado. Nada foi alterado.")
                        return 1
                seed.remove(db, owner)
                print("Dados demo removidos. Seus serviços reais não foram alterados.")
            elif args.command == "remove":
                print("Não há dados demo nesta conta. Nada foi alterado.")
                return 0

            if args.command in {"add", "reset"}:
                print("Gerando 30 dias de histórico (pode levar alguns segundos)...")
                created = seed.add(db, owner)
                _print_summary("Dados demo criados:", created)
            invalidate_public_status(owner.status_page_slug)
            return 0
        except seed.DemoDataError as exc:
            print(f"Erro: {exc}", file=sys.stderr)
            return 2


if __name__ == "__main__":
    sys.exit(main())
