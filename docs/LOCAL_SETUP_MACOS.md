# Running PulseMonitor locally on macOS (without Docker)

This is the exact sequence that was executed and verified on an Intel MacBook (macOS 13.7,
no Homebrew, no usable Docker) on 2026-12-12. Every command runs from the **project root** in the
VS Code terminal unless it says otherwise.

| Component | Version verified | Where it comes from |
|---|---|---|
| Python | 3.12.13 | `uv` (system `python3` is 3.9: too old) |
| Node.js / npm | 26.13.1 / 11.20.0 | already installed |
| PostgreSQL | 16.16 | compiled from the official source into `~/.local/pgsql-16` |
| Redis | 7.4.12 | compiled from the official source into `~/.local/redis` |

`scripts/dev-services.sh` also finds Homebrew installs (`postgresql@16`, `redis`) or anything on
`PATH`; set `PG_BIN_DIR` / `REDIS_BIN_DIR` to override.

## 0. One-time: PostgreSQL 16 and Redis 7 without Homebrew

Skip this if `~/.local/pgsql-16/bin/postgres --version` and `~/.local/redis/bin/redis-server --version`
already work. Needs the Xcode Command Line Tools (`xcode-select --install`).

```bash
mkdir -p ~/.local/src/pulsemonitor-deps && cd ~/.local/src/pulsemonitor-deps
curl -fLO https://download.redis.io/releases/redis-7.4.12.tar.gz
curl -fLO https://ftp.postgresql.org/pub/source/v16.16/postgresql-16.16.tar.bz2
curl -fLO https://ftp.postgresql.org/pub/source/v16.16/postgresql-16.16.tar.bz2.sha256
shasum -a 256 -c postgresql-16.16.tar.bz2.sha256
echo "56588ee1648539556f2b6cf4e873e3734afbbe40fa952fec2fcd6b6d7dae2924  redis-7.4.12.tar.gz" | shasum -a 256 -c
tar xzf redis-7.4.12.tar.gz && make -C redis-7.4.12 -j4 && make -C redis-7.4.12 PREFIX="$HOME/.local/redis" install
tar xjf postgresql-16.16.tar.bz2 && cd postgresql-16.16
./configure --prefix="$HOME/.local/pgsql-16" --without-icu --without-readline && make -j4 && make install
cd -   # back to the project root afterwards
```

The Redis checksum is the one published in the official `redis/redis-hashes` list.

## 1. Dependencies

```bash
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
cd ../frontend
npm ci
cd ..
```

`npm ci` prints a warning about `fsevents` install scripts; it is harmless (optional macOS file
watcher package).

## 2. Environment, PostgreSQL and Redis

```bash
./scripts/dev-services.sh init
```

This creates `backend/.env` (mode 600, random database password and random 64-char JWT secret,
never committed), initialises a PostgreSQL cluster in `~/.local/var/pulsemonitor/postgres`,
starts PostgreSQL on `127.0.0.1:5432` and Redis on `127.0.0.1:6379`, and creates the
`pulsemonitor` and `pulsemonitor_test` databases. Running it again is safe: it keeps what exists.

Later sessions only need:

```bash
./scripts/dev-services.sh start     # or: stop / status
```

## 3. Migrations

```bash
cd backend && .venv/bin/alembic upgrade head && .venv/bin/alembic current && cd ..
```

Expected: `23ca26270ea7 (head)`.

## 4. Check everything before starting the app

```bash
backend/.venv/bin/python scripts/doctor.py --setup
```

It checks Python/Node versions, that every pinned package is installed, `backend/.env`
(required variables, JWT secret length, file permissions), PostgreSQL and Redis connectivity and
versions (Redis must be ≥ 6.2 for Celery 5.7), and that the database is at the latest migration.
Exit code 1 on any failure; secrets are never printed.

## 5. Start the four processes (one VS Code terminal each)

```bash
cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
```

```bash
cd backend && .venv/bin/celery -A app.workers.celery_app worker -Q checks,scheduler --pool threads --concurrency 8 --loglevel INFO
```

```bash
cd backend && .venv/bin/celery -A app.workers.celery_app beat --loglevel INFO --schedule "$HOME/.local/var/pulsemonitor/celerybeat-schedule"
```

```bash
cd frontend && npm run dev
```

About the worker pool: with Celery 5.7 the default prefork pool was verified to start and run
tasks on macOS. `--pool threads` is still recommended because checks spend their time waiting on
the network, and threads are lighter than spawned processes.

## 6. Verify the running app

```bash
backend/.venv/bin/python scripts/doctor.py
```

Besides the setup checks it calls `/api/health` and `/api/docs`, loads the Vite app and its
`/api` proxy, pings the Celery worker and its queues, waits one scheduler tick to prove Beat is
dispatching, and reports when the last automatic check was recorded.

| URL | What |
|---|---|
| http://localhost:5173 | Web app (create an account at `/register`) |
| http://localhost:8000/api/docs | Swagger UI |

## Tests

```bash
cd backend && .venv/bin/pytest --cov=app && cd ..
```

`TEST_DATABASE_URL` is read from `backend/.env` automatically (an environment variable wins).
The test database is wiped on every run; never point it at real data.

## Stopping

`Ctrl+C` in each of the four terminals, then:

```bash
./scripts/dev-services.sh stop
```

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `port 5432 is already used` | another PostgreSQL is running: `lsof -nP -iTCP:5432 -sTCP:LISTEN` |
| Worker logs `ZRANGE … BYSCORE` / `ERR syntax error` | Redis older than 6.2 |
| `password authentication failed` | `backend/.env` was regenerated after the cluster was created: restore the old file or delete `~/.local/var/pulsemonitor/postgres` and run `init` again (this erases local data) |
| Two `401` errors in the browser console on first load | a token from an older database/secret was still in localStorage; the app clears it and shows the login page |
| `docker: bad CPU type in executable` | the installed Docker Desktop is the Apple-silicon build on an Intel Mac; install the Intel build (Docker supports only the three latest macOS releases) |
