from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.infrastructure.models import AuditEvent


@dataclass(frozen=True)
class Origin:
    """Where an action came from."""

    ip_address: str | None = None
    correlation_id: str | None = None


def record(
    session: Session,
    event_type: str,
    *,
    actor_id: int | None = None,
    entity_type: str,
    entity_id: object = None,
    reason: str | None = None,
    before: dict | None = None,
    after: dict | None = None,
    origin: Origin = Origin(),
) -> None:
    """Add an event to the caller's transaction, so action and audit commit together."""
    session.add(
        AuditEvent(
            event_type=event_type,
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=None if entity_id is None else str(entity_id),
            reason=reason,
            before_json=before,
            after_json=after,
            ip_address=origin.ip_address,
            correlation_id=origin.correlation_id,
        )
    )
