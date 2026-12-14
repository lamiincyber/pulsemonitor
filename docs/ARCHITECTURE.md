# PulseMonitor — Architecture & technical decisions

This document explains **how** PulseMonitor works and **why** it was built this way. Each section
ends with the concept behind the decision, so it can double as interview preparation.

---

## 1. Components

| Component | Process | Role |
|---|---|---|
| **API** | `uvicorn app.main:app` | REST API (FastAPI). Authentication, CRUD, metrics, public status page. |
| **Scheduler** | `celery … beat` | Emits a `dispatch_due_checks` message every `SCHEDULER_TICK_SECONDS` (15 s). Never makes HTTP calls itself. |
| **Workers** | `celery … worker -Q checks,scheduler` | Run `dispatch_due_checks` (claims due services) and `run_service_check` (probes one URL). Scale horizontally. |
| **PostgreSQL** | — | Source of truth: users, services, checks, incidents, notifications. |
| **Redis** | — | Celery broker, per-service distributed lock, rate-limit counters. Holds no durable data. |
| **Web** | Nginx | Serves the built React app and reverse-proxies `/api` (same origin → no CORS in production). |

> **Concept — separating web and background work.** An HTTP request must answer in milliseconds;
> monitoring makes slow, unpredictable network calls. Putting checks in workers keeps the API fast,
> lets each side scale independently, and a crash in one doesn't take down the other.

---

## 2. Backend layers

```
api/routes  →  services  →  repositories  →  models
   (HTTP)      (rules)       (SQL)            (tables)
```

* **Routes** only translate HTTP ↔ Python. Example: `POST /services/{id}/pause` calls
  `ServiceManager.pause(user, id)` and serializes the result.
* **Services** hold the rules and know nothing about HTTP — that is why the same
  `MonitoringService.run_check` is called by the API (manual check) and by the Celery task.
* **Repositories** are the only place that builds SQL.
* **Dependency injection** (`Depends`) provides the DB session, the current user, the rate limiter
  and the service objects. Tests override the same dependencies to inject fake DNS and HTTP.

> **Concept — Single Responsibility / Dependency Inversion.** Each layer has one reason to change.
> Because services receive their collaborators (prober, resolver, notification channels) instead of
> creating hidden globals, they are easy to test and to extend.

---

## 3. Scheduling without duplicate checks

The naive approach — "every minute, enqueue every active service" — breaks as soon as there are
two schedulers, a slow queue, or intervals that aren't multiples of the tick. PulseMonitor stores a
`next_check_at` per service and uses a **claim** pattern:

```sql
SELECT … FROM monitored_services
WHERE is_active AND (next_check_at IS NULL OR next_check_at <= now())
ORDER BY next_check_at NULLS FIRST
LIMIT 200
FOR UPDATE SKIP LOCKED;
-- same transaction:
UPDATE … SET next_check_at = now() + interval_seconds;
COMMIT;
```

* `FOR UPDATE` locks the selected rows; `SKIP LOCKED` makes a concurrent scheduler skip them instead
  of waiting → two dispatchers never claim the same service.
* Moving `next_check_at` forward in the same transaction reserves the slot: a service is dispatched
  **at most once per interval**, even if the queue is backed up.
* A composite index `(is_active, next_check_at)` keeps this query cheap.

Second line of defence: `run_service_check` takes a Redis lock `check:{service_id}` with a TTL. If a
message is delivered twice (Celery's `acks_late` favours at-least-once), the duplicate is skipped.

Failure handling: tasks use `acks_late` + `reject_on_worker_lost` (a crashed worker's task is
re-queued), retry with exponential backoff on database `OperationalError`, and have soft/hard time
limits. If enqueueing fails after the slot was reserved, that service simply waits for its next
interval — a deliberate *at-most-once per slot* trade-off.

> **Concept — idempotency and delivery guarantees.** Message queues give *at-least-once* delivery,
> so consumers must tolerate duplicates. Here the database reservation and the Redis lock make the
> effective behaviour "one check per service per interval".

---

## 4. Running one check

`MonitoringService.run_check`:

1. Load the service (no lock) and **probe** it. The network call happens **without** holding a DB
   row lock, so a 30 s timeout never blocks other transactions.
2. Lock the service row (`SELECT … FOR UPDATE`), insert the `monitoring_checks` row, update
   `status`, `consecutive_failures`, `last_*` fields.
3. Ask `IncidentService` to open or resolve an incident; it may emit notifications.
4. Commit once — the check, the status change, the incident and the notification are atomic.

Classification (`CheckResult`):

| Result | Meaning | Counts against availability? |
|---|---|---|
| `success` | Expected status (default 2xx/3xx, or the configured code) | ✔ (as up) |
| `failure` | The server answered with an unexpected status, or too many redirects | ✔ (as down) |
| `timeout` | No response within `timeout_seconds` | ✔ (as down) |
| `connection_error` | DNS failure, refused connection, TLS error… | ✔ (as down) |
| `blocked` | The SSRF guard refused the destination | ✘ excluded |
| `internal_error` | A bug/resource problem **in the monitor** | ✘ excluded |

> **Concept — distinguishing the monitor's failures from the target's.** If the monitor crashes,
> reporting the customer's API as "down" would be a false alarm. Excluded checks are still stored
> and shown, but they don't change status, don't open incidents and are left out of the
> availability denominator.

---

## 5. Incidents

* After each downtime result, `consecutive_failures` is incremented; at `failure_threshold`
  (default 3, configurable 1–10 per user) the service becomes `down` and an incident opens with
  status **Investigating**. Below the threshold the service is `degraded`.
* While the incident is open, further failures only increment its `failed_checks`.
* The first `success` resolves it (`resolved_at = check time`), status **Resolved**, and (if enabled)
  a recovery notification is sent. Users can move it to **Identified** or resolve it manually.
* **Deduplication** is enforced twice: the service row lock serializes writers, and a partial
  unique index guarantees it at the database level:

  ```sql
  CREATE UNIQUE INDEX uq_incidents_one_open_per_service
      ON incidents (service_id) WHERE resolved_at IS NULL;
  ```

> **Concept — let the database enforce invariants.** Application checks can race; constraints
> can't. A partial index expresses "unique among open incidents" precisely.

---

## 6. Metrics in SQL

Availability, average/min/max and **p95** latency are computed by PostgreSQL with aggregate
`FILTER` clauses and `percentile_cont(0.95) WITHIN GROUP (ORDER BY …)`. Chart series are produced
with fixed-width time buckets:

```sql
to_timestamp(floor(extract(epoch FROM checked_at) / :bucket) * :bucket)
```

Bucket width depends on the period: 5 min (1 h), 1 h (24 h), 6 h (7 d), 1 day (30 d). The
`(service_id, checked_at)` index serves every range query. The dashboard's "average availability"
is the mean of per-service availabilities (each service weighs the same); the time series is
weighted by number of checks.

Latency statistics only include successful checks — a timeout's "duration" is just the timeout.

> **Concept — push aggregation to the database.** Sending 40 000 rows to Python to compute an
> average wastes I/O and memory; the database does it next to the data, using indexes.

---

## 7. SSRF protection

A monitoring service makes requests to URLs chosen by its users — a textbook **Server-Side
Request Forgery** surface (e.g. `http://169.254.169.254/` returns cloud credentials). Layers, in
`app/utils/url_guard.py` and `app/services/http_probe.py`:

1. **Syntax**: `http`/`https` only, host required, no `user:pass@`.
2. **Names**: `localhost`, `*.localhost`, `*.local`, `*.internal`, `*.lan`, single-label hosts are refused.
3. **Resolution**: every A/AAAA answer must satisfy `ipaddress.is_global` and not be multicast or
   reserved. IPv4 embedded in IPv6 (`::ffff:127.0.0.1`, 6to4, Teredo, NAT64 `64:ff9b::/96`) is
   unwrapped and checked. One bad answer rejects the whole host (no "mixed" round-robin tricks).
4. **DNS pinning**: the request is sent to the validated IP; the original hostname goes in the
   `Host` header and in TLS SNI (`sni_hostname`), so certificates are still verified correctly. This
   closes the **DNS rebinding** window between "validate" and "connect".
5. **Redirects**: never followed automatically; each `Location` repeats steps 1–4 (max 5 hops).
6. `trust_env=False` (no environment proxies), streaming response closed after headers (no body
   download), safe methods only.

Validation runs at registration (clear error for the user) **and** at every check (DNS can change).

---

## 8. Authentication

* **Hashing**: Argon2id (`pwdlib`), the current OWASP recommendation — memory-hard, slow to brute
  force on GPUs. Unknown e-mails still run a dummy verification so response time doesn't reveal
  which accounts exist.
* **JWT** (HS256) with `sub`, `exp`, `type` and `ver` claims. `ver` must equal the user's
  `token_version`; it is incremented on password change/reset, revoking every older token without a
  token blacklist.
* **Logout** is client-side (token discarded). Server-side "logout everywhere" = password change.
* **Password reset**: a 256-bit random token is e-mailed; only its SHA-256 is stored; single use;
  30 minutes. E-mail delivery is behind an `EmailSender` protocol — the shipped implementation logs
  the message (no SMTP credentials in a portfolio project).

> **Concept — stateless tokens vs. revocation.** JWTs can't be "deleted"; a per-user version
> counter gives targeted revocation while keeping verification a single indexed lookup.

---

## 9. Frontend

* **TanStack Query** owns server state: caching, background refetch every 15 s (live dashboard),
  `keepPreviousData` for flicker-free pagination, and cache invalidation after mutations.
* **Axios** interceptors attach the JWT and log the user out on a 401.
* **React Hook Form + Zod** give instant client validation; the server remains the authority, and
  its pt-BR error messages are displayed when it rejects something (e.g. a domain that resolves to
  a private IP).
* Components follow the shadcn/ui approach: accessible Radix primitives styled with Tailwind
  tokens defined once in `index.css` (`--color-card`, `--color-success`, …).
* Charts: one measure per chart (no dual axes); status colours are always paired with a label,
  tooltip or legend, never colour alone.

---

## 10. Testing strategy

* Pytest against **real PostgreSQL**: the schema is created by running the Alembic migrations, so
  migrations, constraints, partial indexes, `percentile_cont` and `SKIP LOCKED` are exercised for
  real. Tables are truncated between tests.
* The network is never touched: a fake DNS resolver and `httpx.MockTransport` simulate the internet,
  making timeout/redirect/SSRF tests deterministic.
* FastAPI dependency overrides inject those fakes into the running app; Celery tasks are called
  in-process.

## 11. Known trade-offs

* `monitoring_checks` grows linearly; a retention job deletes rows older than `CHECK_RETENTION_DAYS`.
  At larger scale: monthly partitions or TimescaleDB.
* Single probe location: a network problem near the worker looks like an outage. Multi-region
  probes with quorum would fix it.
* The JWT is kept in `localStorage` (simple, no CSRF surface) — an XSS would expose it. An HttpOnly
  refresh-cookie flow is on the roadmap.
