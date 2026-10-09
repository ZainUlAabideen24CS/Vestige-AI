from sqlalchemy.orm import Session

from app.models.action_item import ActionItem
from app.models.user import User


def release_open_tasks(
    db: Session,
    user_id: int,
    project_id: int | None = None,
) -> list[int]:
    """
    Move a leaving employee's pending / in-progress tasks back
    to "Needs Your Review" so the project manager can reassign
    them. Done tasks stay with the employee as history.

    Does NOT commit. Returns the released task ids so the caller
    can commit and then re-index them.
    """

    query = (
        db.query(ActionItem)
        .filter(ActionItem.assigned_user_id == user_id)
        .filter(ActionItem.status.in_(("pending", "in_progress")))
    )

    if project_id is not None:
        query = query.filter(ActionItem.project_id == project_id)

    leaver = db.get(User, user_id)
    leaver_name = leaver.full_name if leaver else None

    released_ids = []

    for item in query.all():
        item.assigned_name_raw = leaver_name or item.assigned_name_raw
        item.assigned_user_id = None
        item.needs_confirmation = True
        item.confidence = "released"
        item.assigned_by = None
        released_ids.append(item.id)

    return released_ids