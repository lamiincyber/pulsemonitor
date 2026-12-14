"""Demonstration data: 10 services with 30 days of history, created and removed safely.

How the history is produced
---------------------------
Nothing on the dashboard is typed in by hand. For every demo service the seed plans a
timeline of probe outcomes (latency, HTTP status, timeouts, connection errors) at the
service's own interval, then *replays* it through the same rules the worker uses:

* ``MonitoringService._apply_outcome`` updates status, failure counter and ``last_*`` fields;
* ``IncidentService.evaluate`` opens an incident after ``failure_threshold`` consecutive
  failures, resolves it on recovery and emits the in-app notifications.

So the services' status, incidents, notifications, availability and response-time charts
are all derived from the stored checks exactly as they would be for real monitoring.

Isolation
---------
* Every demo service has ``is_demo = true``; checks and incidents hang off those services and
  notifications reference them, so all demo rows are identifiable.
* Demo services are never probed (scheduler query), never shown on the public status page and
  read-only through the API (see ``ServiceManager.get_editable``).
* ``remove`` deletes only demo services of the given account, their notifications and — via
  ``ON DELETE CASCADE`` — their checks and incidents. Real services are never touched.
* ``add`` refuses to run if demo data already exists or a real service has the same name.
"""

from __future__ import annotations

import math
import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from app.models import (
    CheckResult,
    HttpMethod,
    Incident,
    MonitoredService,
    MonitoringCheck,
    Notification,
    ServiceStatus,
    User,
)
from app.repositories.notification_repository import NotificationRepository
from app.services.http_probe import ProbeOutcome
from app.services.incident_service import IncidentService
from app.services.monitoring_service import MonitoringService
from app.services.notification_service import NotificationService
from app.utils.time import utcnow

HISTORY_DAYS = 30
DEMO_DESCRIPTION_PREFIX = "[DEMO] "
INSERT_BATCH = 5_000
# Older notifications are created as read so the bell shows only the recent ones.
UNREAD_WINDOW = timedelta(hours=24)


class DemoDataError(Exception):
    """A precondition for adding or removing demo data is not met (nothing was changed)."""


@dataclass(frozen=True)
class Outage:
    days_ago: float  # when it started
    minutes: int  # how long the target kept failing
    kind: str  # "timeout" | "conn" | "http500" | "http502" | "http503" | "http504"


@dataclass(frozen=True)
class Scenario:
    name: str
    host: str
    description: str
    final: str  # "up" | "down" | "degraded" | "paused"
    interval: int = 300
    timeout: int = 10
    method: HttpMethod = HttpMethod.GET
    expected_status: int | None = None
    latency_ms: int = 150
    jitter_ms: int = 40
    spike_probability: float = 0.0
    sporadic_failure_probability: float = 0.0
    sporadic_days: float = HISTORY_DAYS
    outages: tuple[Outage, ...] = ()
    trailing_kind: str = "timeout"  # failure kind at the end, for "down"/"degraded"
    trailing_minutes: int = 0  # how long a "down" service has been failing
    paused_days_ago: float = 0.0


SCENARIOS: tuple[Scenario, ...] = (
    Scenario(
        name="API de Pagamentos",
        host="pagamentos",
        description="Gateway de cobrança e conciliação de pagamentos.",
        final="up",
        interval=120,
        expected_status=200,
        latency_ms=180,
        jitter_ms=55,
        spike_probability=0.01,
        sporadic_failure_probability=0.003,
        outages=(Outage(21.3, 18, "http503"), Outage(6.6, 10, "timeout")),
    ),
    Scenario(
        name="API de Usuários",
        host="usuarios",
        description="Cadastro, perfis e preferências de usuários.",
        final="up",
        latency_ms=95,
        jitter_ms=25,
        sporadic_failure_probability=0.002,
        outages=(Outage(12.2, 25, "http500"),),
    ),
    Scenario(
        name="API de Autenticação",
        host="auth",
        description="Login, emissão e renovação de tokens.",
        final="up",
        interval=120,
        latency_ms=60,
        jitter_ms=15,
        sporadic_failure_probability=0.001,
    ),
    Scenario(
        name="API de Produtos",
        host="produtos",
        description="Catálogo, preços e busca de produtos.",
        final="up",
        latency_ms=240,
        jitter_ms=70,
        spike_probability=0.02,
        outages=(Outage(17.5, 40, "conn"), Outage(2.4, 15, "http502")),
    ),
    Scenario(
        name="API de Clientes",
        host="clientes",
        description="Dados cadastrais e histórico de clientes (HEAD).",
        final="up",
        method=HttpMethod.HEAD,
        latency_ms=130,
        jitter_ms=35,
        outages=(Outage(9.1, 12, "timeout"),),
    ),
    Scenario(
        name="API de Pedidos",
        host="pedidos",
        description="Criação e acompanhamento de pedidos. Instável nas últimas horas.",
        final="degraded",
        latency_ms=320,
        jitter_ms=110,
        spike_probability=0.08,
        sporadic_failure_probability=0.03,
        sporadic_days=3,
        outages=(Outage(1.2, 20, "timeout"),),
        trailing_kind="http504",
    ),
    Scenario(
        name="API de Notificações",
        host="notificacoes",
        description="Envio de e-mails, SMS e push. Respostas lentas intermitentes.",
        final="degraded",
        latency_ms=210,
        jitter_ms=60,
        spike_probability=0.05,
        sporadic_failure_probability=0.02,
        sporadic_days=4,
        outages=(Outage(4.3, 30, "http503"),),
        trailing_kind="timeout",
    ),
    Scenario(
        name="API de Estoque",
        host="estoque",
        description="Saldo e reserva de estoque por centro de distribuição.",
        final="down",
        latency_ms=150,
        jitter_ms=40,
        outages=(Outage(25.0, 20, "conn"),),
        trailing_kind="conn",
        trailing_minutes=55,
    ),
    Scenario(
        name="API de Integrações",
        host="integracoes",
        description="Webhooks e integrações com parceiros (ERP, marketplace).",
        final="down",
        interval=600,
        timeout=15,
        latency_ms=420,
        jitter_ms=120,
        outages=(Outage(14.0, 60, "http500"),),
        trailing_kind="timeout",
        trailing_minutes=35,
    ),
    Scenario(
        name="API de Relatórios",
        host="relatorios",
        description="Geração de relatórios gerenciais. Pausado para manutenção.",
        final="paused",
        interval=600,
        timeout=30,
        latency_ms=850,
        jitter_ms=260,
        spike_probability=0.03,
        outages=(Outage(19.0, 45, "timeout"),),
        paused_days_ago=3,
    ),
)


@dataclass
class DemoSummary:
    services: int = 0
    checks: int = 0
    incidents: int = 0
    open_incidents: int = 0
    notifications: int = 0
    by_status: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- public API


def find_user(db: Session, email: str) -> User:
    user = db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))
    if user is None:
        raise DemoDataError(f"Nenhuma conta com o e-mail {email!r}.")
    return user


def summary(db: Session, owner: User) -> DemoSummary:
    ids = _demo_service_ids(db, owner)
    result = DemoSummary(services=len(ids))
    if not ids:
        return result
    result.checks = db.scalar(
        select(func.count()).select_from(MonitoringCheck).where(MonitoringCheck.service_id.in_(ids))
    )
    result.incidents = db.scalar(
        select(func.count()).select_from(Incident).where(Incident.service_id.in_(ids))
    )
    result.open_incidents = db.scalar(
        select(func.count())
        .select_from(Incident)
        .where(Incident.service_id.in_(ids), Incident.resolved_at.is_(None))
    )
    result.notifications = db.scalar(
        select(func.count()).select_from(Notification).where(_demo_notifications(owner, ids))
    )
    rows = db.execute(
        select(MonitoredService.status, func.count())
        .where(MonitoredService.id.in_(ids))
        .group_by(MonitoredService.status)
    )
    result.by_status = {str(status): count for status, count in rows}
    return result


def add(
    db: Session,
    owner: User,
    *,
    now: datetime | None = None,
    seed: int = 2026,
    days: int = HISTORY_DAYS,
) -> DemoSummary:
    """Create every demo service and its history in ONE transaction (all or nothing)."""
    if _demo_service_ids(db, owner):
        raise DemoDataError(
            "Esta conta já tem dados demonstrativos. Use 'reset' para recriá-los "
            "ou 'remove' para apagá-los."
        )
    taken = set(
        db.scalars(
            select(func.lower(MonitoredService.name)).where(MonitoredService.owner_id == owner.id)
        )
    )
    clashes = [s.name for s in SCENARIOS if s.name.lower() in taken]
    if clashes:
        raise DemoDataError(
            "Já existem serviços reais com estes nomes (nada foi alterado): " + ", ".join(clashes)
        )

    now = now or utcnow()
    warnings: list[str] = []
    try:
        for scenario in SCENARIOS:
            # Deterministic, non-cryptographic: only shapes fake latency and failures.
            rng = random.Random(f"{seed}:{scenario.name}")  # noqa: S311
            _seed_service(db, owner, scenario, now, rng, warnings, days)
        db.commit()
    except Exception:
        db.rollback()
        raise
    result = summary(db, owner)
    result.warnings = warnings
    return result


def remove(db: Session, owner: User) -> DemoSummary:
    """Delete this account's demo services, their notifications, checks and incidents.

    Only rows reachable from services with ``is_demo = true`` are deleted.
    """
    before = summary(db, owner)
    ids = _demo_service_ids(db, owner)
    if not ids:
        return before
    try:
        db.execute(delete(Notification).where(_demo_notifications(owner, ids)))
        # checks and incidents go with the services (ON DELETE CASCADE)
        db.execute(
            delete(MonitoredService).where(
                MonitoredService.id.in_(ids),
                MonitoredService.owner_id == owner.id,
                MonitoredService.is_demo.is_(True),
            )
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return before


# --------------------------------------------------------------------------- internals


def _demo_service_ids(db: Session, owner: User) -> list[uuid.UUID]:
    return list(
        db.scalars(
            select(MonitoredService.id).where(
                MonitoredService.owner_id == owner.id, MonitoredService.is_demo.is_(True)
            )
        )
    )


def _demo_notifications(owner: User, ids: list[uuid.UUID]):
    demo_incidents = select(Incident.id).where(Incident.service_id.in_(ids))
    return (Notification.user_id == owner.id) & (
        Notification.service_id.in_(ids) | Notification.incident_id.in_(demo_incidents)
    )


class _ReplayClock:
    def __init__(self, now: datetime) -> None:
        self.now = now
        self.current = now


class _BackdatedInAppChannel:
    """In-app delivery, dated at the replayed check instead of the moment the seed runs."""

    def __init__(self, db: Session, clock: _ReplayClock) -> None:
        self.repository = NotificationRepository(db)
        self.clock = clock

    def deliver(self, user: User, notification: Notification) -> None:
        notification.created_at = self.clock.current
        if self.clock.current < self.clock.now - UNREAD_WINDOW:
            notification.read_at = self.clock.current
        self.repository.add(notification)


def _seed_service(
    db: Session,
    owner: User,
    scenario: Scenario,
    now: datetime,
    rng: random.Random,
    warnings: list[str],
    days: int,
) -> None:
    threshold = owner.failure_threshold
    times = _timeline(scenario, now, rng, days)
    planned = _plan_outcomes(scenario, times, threshold, rng, warnings)

    service = MonitoredService(
        owner_id=owner.id,
        name=scenario.name,
        url=f"https://{scenario.host}.demo.pulsemonitor.example/health",
        description=DEMO_DESCRIPTION_PREFIX + scenario.description,
        http_method=scenario.method,
        expected_status_code=scenario.expected_status,
        interval_seconds=scenario.interval,
        timeout_seconds=scenario.timeout,
        is_active=True,
        is_public=False,
        is_demo=True,
        status=ServiceStatus.PENDING,
        consecutive_failures=0,
        created_at=times[0] - timedelta(seconds=scenario.interval),
    )
    db.add(service)
    db.flush()

    clock = _ReplayClock(now)
    incidents = IncidentService(
        db, notifications=NotificationService(db, [_BackdatedInAppChannel(db, clock)])
    )
    incident_open = False
    rows: list[dict] = []
    for checked_at, outcome in zip(times, planned, strict=True):
        clock.current = checked_at
        rows.append(
            {
                "service_id": service.id,
                "checked_at": checked_at,
                "result": outcome.result,
                "status_code": outcome.status_code,
                "response_time_ms": outcome.response_time_ms,
                "error_message": outcome.error_message,
                "is_manual": False,
            }
        )
        # The worker's own rules: status, counters, last_* fields...
        MonitoringService._apply_outcome(service, outcome, checked_at, threshold)
        # ...and incidents/notifications. evaluate() only acts on a failure, or on a success
        # while an incident is open, so other checks can skip it without changing the result.
        is_failure = outcome.result.counts_as_downtime
        if is_failure or incident_open:
            check = MonitoringCheck(
                service_id=service.id,
                checked_at=checked_at,
                result=outcome.result,
                status_code=outcome.status_code,
                response_time_ms=outcome.response_time_ms,
                error_message=outcome.error_message,
            )
            incidents.evaluate(service, check, owner)
            # The worker commits after every check; the replay must at least flush, or the
            # next evaluate() would still find an incident resolved here as open in the DB.
            db.flush()
            incident_open = is_failure and (
                incident_open or service.consecutive_failures >= threshold
            )

    for start in range(0, len(rows), INSERT_BATCH):
        db.execute(insert(MonitoringCheck), rows[start : start + INSERT_BATCH])

    service.next_check_at = times[-1] + timedelta(seconds=scenario.interval)
    if scenario.final == "paused":
        # Same effect as ServiceManager.pause (which also closes an open incident).
        service.is_active = False
        service.status = ServiceStatus.PAUSED
        service.next_check_at = None
        incidents.resolve_open_for_service(service.id)
    db.flush()


def _timeline(scenario: Scenario, now: datetime, rng: random.Random, days: int) -> list[datetime]:
    """Check instants, oldest first, at the service's interval (with a random phase)."""
    end = now - timedelta(seconds=rng.uniform(5, min(scenario.interval, 90)))
    if scenario.final == "paused":
        end = now - timedelta(days=scenario.paused_days_ago)
    count = int(days * 86_400 / scenario.interval)
    return [end - timedelta(seconds=scenario.interval * k) for k in range(count - 1, -1, -1)]


def _plan_outcomes(
    scenario: Scenario,
    times: list[datetime],
    threshold: int,
    rng: random.Random,
    warnings: list[str],
) -> list[ProbeOutcome]:
    n = len(times)
    kinds: list[str | None] = [None] * n  # None = success

    def at_least_threshold(minutes: int) -> int:
        return max(threshold, math.ceil(minutes * 60 / scenario.interval))

    end = times[-1]
    for outage in scenario.outages:
        start = end - timedelta(days=outage.days_ago)
        if start < times[0]:
            continue  # older than the generated history
        first = next((i for i, t in enumerate(times) if t >= start), None)
        if first is None:
            continue
        for i in range(first, min(n, first + at_least_threshold(outage.minutes))):
            kinds[i] = outage.kind

    trailing = 0
    if scenario.final == "down":
        trailing = at_least_threshold(scenario.trailing_minutes)
    elif scenario.final == "degraded":
        trailing = threshold - 1  # failing, but not yet enough to count as down
        if trailing == 0:
            warnings.append(
                f"{scenario.name}: com limite de 1 falha não existe estado 'instável'; "
                "o serviço ficará online com latência alta."
            )
    for i in range(n - trailing, n):
        kinds[i] = scenario.trailing_kind
    # keep one success right before a degraded tail so it cannot reach the threshold
    if scenario.final == "degraded" and trailing and n - trailing - 1 >= 0:
        kinds[n - trailing - 1] = None

    sporadic_from = end - timedelta(days=scenario.sporadic_days)
    protected_tail = trailing + 2
    for i in range(1, n - protected_tail):
        if (
            kinds[i] is None
            and kinds[i - 1] is None
            and kinds[i + 1] is None
            and times[i] >= sporadic_from
            and rng.random() < scenario.sporadic_failure_probability
        ):
            kinds[i] = rng.choice(("timeout", "http503", "conn"))

    return [_outcome(scenario, kind, times[i], rng) for i, kind in enumerate(kinds)]


def _latency(scenario: Scenario, moment: datetime, rng: random.Random) -> int:
    # Busier during Brazilian business hours (UTC-3), quieter at night.
    local_hour = (moment.hour - 3) % 24
    load = 1 + 0.25 * math.sin((local_hour - 8) / 24 * 2 * math.pi)
    value = rng.gauss(scenario.latency_ms * load, scenario.jitter_ms)
    if rng.random() < scenario.spike_probability:
        value *= rng.uniform(2.5, 6)
    return max(12, min(int(value), scenario.timeout * 1000 - 50))


def _outcome(
    scenario: Scenario, kind: str | None, moment: datetime, rng: random.Random
) -> ProbeOutcome:
    """Outcomes shaped exactly like HttpProber's (same result codes and messages)."""
    if kind is None:
        status = scenario.expected_status or 200
        return ProbeOutcome(CheckResult.SUCCESS, status, _latency(scenario, moment, rng))
    if kind == "timeout":
        return ProbeOutcome(
            CheckResult.TIMEOUT,
            None,
            scenario.timeout * 1000 + rng.randint(3, 60),
            f"Sem resposta em {scenario.timeout:g}s (timeout).",
        )
    if kind == "conn":
        return ProbeOutcome(
            CheckResult.CONNECTION_ERROR,
            None,
            rng.randint(2, 40),
            "Falha de conexão: [Errno 61] Connection refused",
        )
    status = int(kind.removeprefix("http"))
    expectation = str(scenario.expected_status) if scenario.expected_status else "2xx/3xx"
    return ProbeOutcome(
        CheckResult.FAILURE,
        status,
        max(5, int(_latency(scenario, moment, rng) * 0.4)),
        f"Status HTTP {status} inesperado (esperado {expectation}).",
    )
