import uuid

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, Pagination
from app.api.responses import error_responses
from app.core.exceptions import NotFoundError
from app.repositories.notification_repository import NotificationRepository
from app.schemas.common import MessageResponse, Page
from app.schemas.notification import NotificationRead, UnreadCount
from app.utils.time import utcnow

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=Page[NotificationRead])
def list_notifications(
    user: CurrentUser, db: DbSession, paging: Pagination, unread_only: bool = False
) -> Page[NotificationRead]:
    rows, total = NotificationRepository(db).list_for_user(
        user.id, unread_only=unread_only, offset=paging.offset, limit=paging.page_size
    )
    return Page(
        items=[NotificationRead.model_validate(n) for n in rows],
        total=total,
        page=paging.page,
        page_size=paging.page_size,
    )


@router.get("/unread-count", response_model=UnreadCount)
def unread_count(user: CurrentUser, db: DbSession) -> UnreadCount:
    return UnreadCount(unread=NotificationRepository(db).count_unread(user.id))


@router.patch(
    "/{notification_id}/read", response_model=NotificationRead, responses=error_responses(404)
)
def mark_read(notification_id: uuid.UUID, user: CurrentUser, db: DbSession) -> NotificationRead:
    notification = NotificationRepository(db).get_owned(notification_id, user.id)
    if notification is None:
        raise NotFoundError("Notificação não encontrada.")
    if notification.read_at is None:
        notification.read_at = utcnow()
        db.commit()
    return NotificationRead.model_validate(notification)


@router.post("/read-all", response_model=MessageResponse)
def mark_all_read(user: CurrentUser, db: DbSession) -> MessageResponse:
    count = NotificationRepository(db).mark_all_read(user.id, utcnow())
    db.commit()
    return MessageResponse(message=f"{count} notificação(ões) marcada(s) como lida(s).")
