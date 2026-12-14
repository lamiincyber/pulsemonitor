"""PulseMonitor local environment doctor.

Runs real checks (no assumptions) and prints PASS / WARN / FAIL for each one:

    <venv>/bin/python scripts/doctor.py            # everything, including running processes
    <venv>/bin/python scripts/doctor.py --setup    # tools, deps, .env, databases, migrations

<venv> is wherever the project virtualenv lives (backend/.venv or .venv at the root).

Exit code is 1 when any check fails. Secrets from backend/.env are never printed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
ENV_FILE = BACKEND / ".env"
# The virtualenv running this script (backend/.venv, .venv at the root, or any other).
VENV_BIN = Path(sys.executable).parent

GREEN, YELLOW, RED, BOLD, RESET = "\033[32m", "\033[33m", "\033[31m", "\033[1m", "\033[0m"
results: dict[str, int] = {"PASS": 0, "WARN": 0, "FAIL": 0}


def report(status: str, name: str, detail: str = "") -> None:
    color = {"PASS": GREEN, "WARN": YELLOW, "FAIL": RED}[status]
    results[status] += 1
    print(f"  {color}{status:4}{RESET}  {name}" + (f" — {detail}" if detail else ""))


def section(title: str) -> None:
    print(f"\n{BOLD}{title}{RESET}")


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 30) -> tuple[int, str]:
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argument lists, no shell
            cmd, check=False, cwd=cwd, capture_output=True, text=True, timeout=timeout
        )
    except FileNotFoundError:
        return 127, f"{cmd[0]}: not found"
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s"
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def version_tuple(text: str) -> tuple[int, ...]:
    match = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    return tuple(int(part) for part in match.groups() if part is not None) if match else ()


def guard(name: str, check: Callable[[], None]) -> None:
    try:
        check()
    except Exception as exc:
        report("FAIL", name, f"{type(exc).__name__}: {exc}")


# --------------------------------------------------------------------------- tools


def check_tools() -> None:
    section("1. Tools")
    py = sys.version_info
    if py >= (3, 12):
        report("PASS", f"Python ({VENV_BIN.parent.name})", f"{py.major}.{py.minor}.{py.micro}")
    else:
        report(
            "FAIL",
            f"Python ({VENV_BIN.parent.name})",
            f"{py.major}.{py.minor} found, 3.12+ required",
        )

    code, out = run(["node", "--version"])
    if code == 0 and version_tuple(out) >= (20,):
        report("PASS", "Node.js", out)
    else:
        report("FAIL", "Node.js", out if code == 0 else "not found (20+ required)")
    code, out = run(["npm", "--version"])
    report("PASS" if code == 0 else "FAIL", "npm", out if code == 0 else "not found")


# --------------------------------------------------------------------------- dependencies


def check_python_deps() -> None:
    section("2. Dependencies")
    mismatches, missing = [], []
    for req_file in ("requirements.txt", "requirements-dev.txt"):
        for line in (BACKEND / req_file).read_text().splitlines():
            line = line.split("#", 1)[0].strip()
            if not line or line.startswith("-r"):
                continue
            name, _, wanted = line.partition("==")
            name = re.sub(r"\[.*\]", "", name).strip()
            try:
                installed = metadata.version(name)
            except metadata.PackageNotFoundError:
                missing.append(name)
                continue
            if wanted and installed != wanted.strip():
                mismatches.append(f"{name} {installed} (wants {wanted.strip()})")
    if missing:
        report("FAIL", "Python packages", "missing: " + ", ".join(missing))
    elif mismatches:
        report("WARN", "Python packages", "version differs: " + ", ".join(mismatches))
    else:
        report("PASS", "Python packages", "all pinned versions installed")

    if not (FRONTEND / "node_modules").is_dir():
        report(
            "FAIL", "Frontend packages", "frontend/node_modules missing: run `npm ci` in frontend/"
        )
        return
    code, out = run(["npm", "ls", "--depth=0", "--json"], cwd=FRONTEND, timeout=60)
    problems = json.loads(out or "{}").get("problems", []) if out.startswith("{") else [out]
    if code == 0 and not problems:
        report("PASS", "Frontend packages", "match package-lock.json")
    else:
        report(
            "FAIL", "Frontend packages", "; ".join(problems[:3]) or "npm ls failed: run `npm ci`"
        )


# --------------------------------------------------------------------------- environment

REQUIRED_VARS = ("DATABASE_URL", "REDIS_URL", "JWT_SECRET_KEY", "CORS_ORIGINS", "FRONTEND_URL")
PLACEHOLDERS = ("replace-with", "change-me", "changeme")


def read_env_file() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in ENV_FILE.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def check_env() -> dict[str, str] | None:
    section("3. Environment variables (backend/.env)")
    if not ENV_FILE.is_file():
        report("FAIL", "backend/.env", "not found: run `scripts/dev-services.sh init`")
        return None
    report("PASS", "backend/.env", "exists")
    mode = ENV_FILE.stat().st_mode & 0o777
    if mode & 0o077:
        report("WARN", "backend/.env permissions", f"{oct(mode)}: readable by others (chmod 600)")
    env = read_env_file()
    missing = [var for var in REQUIRED_VARS if not env.get(var)]
    if missing:
        report("FAIL", "Required variables", "missing: " + ", ".join(missing))
    else:
        report("PASS", "Required variables", ", ".join(REQUIRED_VARS))
    secret = env.get("JWT_SECRET_KEY", "")
    if len(secret) < 32 or any(p in secret.lower() for p in PLACEHOLDERS):
        report("FAIL", "JWT_SECRET_KEY", "shorter than 32 chars or still a placeholder")
    else:
        report("PASS", "JWT_SECRET_KEY", f"{len(secret)} chars (value hidden)")
    if "localhost:5173" not in env.get("CORS_ORIGINS", ""):
        report("WARN", "CORS_ORIGINS", "does not include http://localhost:5173 (Vite dev server)")
    if not env.get("TEST_DATABASE_URL"):
        report("WARN", "TEST_DATABASE_URL", "not set: pytest falls back to pulse:pulse@localhost")

    def load_settings() -> None:
        os.chdir(BACKEND)
        sys.path.insert(0, str(BACKEND))
        from app.core.config import get_settings

        settings = get_settings()
        report("PASS", "Settings load", f"environment={settings.environment}")

    guard("Settings load", load_settings)
    return env


# --------------------------------------------------------------------------- PostgreSQL / Redis


def redact(url: str) -> str:
    return re.sub(r"://([^:@/]+):[^@/]+@", r"://\1:***@", url)


def check_postgres(env: dict[str, str]) -> bool:
    section("4. PostgreSQL")
    import psycopg

    ok = True
    for var in ("DATABASE_URL", "TEST_DATABASE_URL"):
        url = env.get(var)
        if not url:
            continue
        conninfo = url.replace("postgresql+psycopg://", "postgresql://")
        try:
            with psycopg.connect(conninfo, connect_timeout=3) as conn:
                version = conn.execute("SHOW server_version").fetchone()[0]
                tz = conn.execute("SHOW timezone").fetchone()[0]
            if version_tuple(version) >= (14,):
                report("PASS", var, f"{redact(url)} — PostgreSQL {version}, server timezone {tz}")
            else:
                report("FAIL", var, f"PostgreSQL {version}: 14+ required")
                ok = False
        except psycopg.OperationalError as exc:
            report("FAIL", var, f"{redact(url)} — {str(exc).strip().splitlines()[0]}")
            ok = ok and var != "DATABASE_URL"
    return ok


def check_redis(env: dict[str, str]) -> bool:
    section("5. Redis")
    import redis

    url = env.get("REDIS_URL", "")
    try:
        client = redis.Redis.from_url(url, socket_connect_timeout=3)
        info = client.info("server")
    except redis.RedisError as exc:
        report("FAIL", "REDIS_URL", f"{url} — {exc}")
        return False
    version = str(info["redis_version"])
    if version_tuple(version) >= (6, 2):
        report("PASS", "REDIS_URL", f"{url} — Redis {version}")
        return True
    report("FAIL", "REDIS_URL", f"Redis {version}: Celery 5.7 needs 6.2+ (ZRANGE … BYSCORE)")
    return False


# --------------------------------------------------------------------------- migrations


def check_migrations(env: dict[str, str]) -> None:
    section("6. Database migrations")
    from alembic.config import Config
    from alembic.runtime.migration import MigrationContext
    from alembic.script import ScriptDirectory
    from sqlalchemy import create_engine, inspect

    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    heads = set(ScriptDirectory.from_config(config).get_heads())
    engine = create_engine(env["DATABASE_URL"])
    try:
        with engine.connect() as conn:
            current = set(MigrationContext.configure(conn).get_current_heads())
            tables = set(inspect(conn).get_table_names())
    finally:
        engine.dispose()
    if current == heads:
        report("PASS", "alembic", f"database at head {', '.join(sorted(heads))}")
    elif not current:
        report("FAIL", "alembic", "no migration applied: run `alembic upgrade head` in backend/")
    else:
        report(
            "FAIL", "alembic", f"database at {current}, code at {heads}: run `alembic upgrade head`"
        )
    expected = {"users", "monitored_services", "monitoring_checks", "incidents", "notifications"}
    if expected <= tables:
        report("PASS", "Tables", ", ".join(sorted(expected)))
    elif current:
        report("FAIL", "Tables", "missing: " + ", ".join(sorted(expected - tables)))


# --------------------------------------------------------------------------- running processes


def http_get(url: str, timeout: float = 5) -> tuple[int, str]:
    request = urllib.request.Request(url, headers={"User-Agent": "pulsemonitor-doctor"})  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:  # noqa: S310 - localhost only
            return resp.status, resp.read(4096).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(512).decode("utf-8", "replace")


def celery(*args: str, timeout: int = 20) -> tuple[int, str]:
    return run([str(VENV_BIN / "celery"), "-A", "app.workers.celery_app", *args], BACKEND, timeout)


def dispatch_count() -> int | None:
    code, out = celery("inspect", "stats", "--json", "--timeout", "3")
    if code != 0:
        return None
    try:
        stats = json.loads(out.splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        return None
    return sum(
        node.get("total", {}).get("app.workers.tasks.dispatch_due_checks", 0)
        for node in stats.values()
    )


def check_running(env: dict[str, str]) -> None:
    section("7. Running application")

    def api() -> None:
        status, body = http_get("http://127.0.0.1:8000/api/health")
        if status == 200 and '"database":"ok"' in body.replace(" ", ""):
            report("PASS", "Backend API", "http://localhost:8000/api/health → database ok")
        else:
            report("FAIL", "Backend API", f"HTTP {status}: {body[:120]}")
        status, _ = http_get("http://127.0.0.1:8000/api/docs")
        report("PASS" if status == 200 else "FAIL", "Swagger UI", f"/api/docs → HTTP {status}")

    def frontend() -> None:
        status, body = http_get("http://localhost:5173/")
        if status == 200 and '<div id="root">' in body:
            report("PASS", "Frontend (Vite)", "http://localhost:5173 serves the app")
        else:
            report("FAIL", "Frontend (Vite)", f"HTTP {status}")
        status, body = http_get("http://localhost:5173/api/health")
        if status == 200 and "ok" in body:
            report("PASS", "Frontend → API proxy", "/api requests reach the backend")
        else:
            report(
                "FAIL", "Frontend → API proxy", f"HTTP {status}: is the backend running on :8000?"
            )

    def worker() -> None:
        code, out = celery("inspect", "ping", "--timeout", "3")
        if code == 0 and "pong" in out:
            nodes = out.count("pong")
            report("PASS", "Celery worker", f"{nodes} worker(s) answered ping")
        else:
            report("FAIL", "Celery worker", "no worker answered ping")
            return
        code, out = celery("inspect", "active_queues", "--json", "--timeout", "3")
        queues = set(re.findall(r'"name":\s*"([^"]+)"', out))
        if {"checks", "scheduler"} <= queues:
            report("PASS", "Worker queues", "consuming checks, scheduler")
        else:
            report(
                "FAIL",
                "Worker queues",
                f"consuming {sorted(queues)}; start with -Q checks,scheduler",
            )

    def beat() -> None:
        code, _ = run(["pgrep", "-f", "celery.*app.workers.celery_app beat"])
        if code != 0:
            report("FAIL", "Celery Beat", "no `celery … beat` process found")
            return
        before = dispatch_count()
        if before is None:
            report("WARN", "Celery Beat", "process running; cannot measure ticks without a worker")
            return
        tick = int(env.get("SCHEDULER_TICK_SECONDS", "15"))
        print(f"        … waiting {tick + 5}s to see Beat schedule a dispatch tick")
        time.sleep(tick + 5)
        after = dispatch_count() or 0
        if after > before:
            report(
                "PASS",
                "Celery Beat",
                f"dispatched {after - before} scheduler tick(s) in {tick + 5}s",
            )
        else:
            report("FAIL", "Celery Beat", "process exists but no dispatch tick reached the worker")

    def recent_checks() -> None:
        from sqlalchemy import create_engine, text

        engine = create_engine(env["DATABASE_URL"])
        try:
            with engine.connect() as conn:
                active = conn.execute(
                    text("SELECT count(*) FROM monitored_services WHERE is_active")
                ).scalar_one()
                last = conn.execute(
                    text(
                        "SELECT extract(epoch FROM now() - max(checked_at)) FROM monitoring_checks"
                    )
                ).scalar_one()
        finally:
            engine.dispose()
        if not active:
            report(
                "WARN",
                "Automatic checks",
                "no active services yet: add one in the UI to see checks",
            )
        elif last is None:
            report("WARN", "Automatic checks", f"{active} active service(s), no check recorded yet")
        else:
            report(
                "PASS",
                "Automatic checks",
                f"{active} active service(s), last check {int(last)}s ago",
            )

    for name, fn in (
        ("Backend API", api),
        ("Frontend", frontend),
        ("Celery worker", worker),
        ("Celery Beat", beat),
        ("Automatic checks", recent_checks),
    ):
        guard(name, fn)


# --------------------------------------------------------------------------- main


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--setup", action="store_true", help="skip the running-process checks")
    args = parser.parse_args()

    print(f"{BOLD}PulseMonitor doctor{RESET}  ({ROOT.name})")
    check_tools()
    guard("Dependencies", check_python_deps)
    env = check_env()
    if env and env.get("DATABASE_URL") and env.get("REDIS_URL"):
        pg_ok = check_postgres(env)
        check_redis(env)
        if pg_ok:
            guard("Migrations", lambda: check_migrations(env))
        if not args.setup:
            check_running(env)

    print(
        f"\n{BOLD}Summary:{RESET} {GREEN}{results['PASS']} passed{RESET}, "
        f"{YELLOW}{results['WARN']} warnings{RESET}, {RED}{results['FAIL']} failed{RESET}"
    )
    return 1 if results["FAIL"] else 0


if __name__ == "__main__":
    if not shutil.which("node"):
        os.environ["PATH"] = "/usr/local/bin:/opt/homebrew/bin:" + os.environ.get("PATH", "")
    sys.exit(main())
