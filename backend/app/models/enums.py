from enum import StrEnum


class ServiceStatus(StrEnum):
    PENDING = "pending"
    UP = "up"
    DEGRADED = "degraded"
    DOWN = "down"
    PAUSED = "paused"


class HttpMethod(StrEnum):
    """Only safe, side-effect free methods are allowed for monitoring."""

    GET = "GET"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"


class CheckResult(StrEnum):
    SUCCESS = "success"
    FAILURE = "failure"  # target answered with an unexpected status code
    TIMEOUT = "timeout"
    CONNECTION_ERROR = "connection_error"
    BLOCKED = "blocked"  # destination rejected by the SSRF guard
    INTERNAL_ERROR = "internal_error"  # failure of the monitor itself, not the target

    @property
    def counts_as_downtime(self) -> bool:
        return self in {
            CheckResult.FAILURE,
            CheckResult.TIMEOUT,
            CheckResult.CONNECTION_ERROR,
        }

    @property
    def is_measurable(self) -> bool:
        """Whether the check says something about the target's availability."""
        return self is CheckResult.SUCCESS or self.counts_as_downtime


class IncidentStatus(StrEnum):
    INVESTIGATING = "investigating"
    IDENTIFIED = "identified"
    RESOLVED = "resolved"


class NotificationType(StrEnum):
    SERVICE_DOWN = "service_down"
    SERVICE_RECOVERED = "service_recovered"
