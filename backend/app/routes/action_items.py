from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import get_db, get_current_user
from app.core.permission import accessible_project_ids, can_access_project

from app.models.user import User
from app.models.action_item import ActionItem


router = APIRouter(
    prefix="/action-items",
    tags=["action-items"],
)


class StatusUpdate(BaseModel):
    status: str  # pending | in_progress | done


def action_item_response(db: Session, item: ActionItem):

    assigned_name = None

    if item.assigned_user_id:
        assigned_user = db.get(User, item.assigned_user_id)
        if assigned_user:
            assigned_name = assigned_user.full_name

    if not assigned_name:
        assigned_name = item.assigned_name_raw

    return {
        "id": item.id,
        "description": item.description,
        "status": item.status,
        "project_id": item.project_id,
        "meeting_id": item.meeting_id,
        "document_id": item.document_id,
        "assigned_user_id": item.assigned_user_id,
        "assigned_name": assigned_name,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
    }


# ============================================================
# MY ACTION ITEMS
# ============================================================

@router.get("/mine")
def my_action_items(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Returns action items assigned to the current user only.
    """

    items = (
        db.query(ActionItem)
        .filter(ActionItem.assigned_user_id == user.id)
        .order_by(ActionItem.created_at.desc())
        .all()
    )

    return [action_item_response(db, i) for i in items]


# ============================================================
# ALL ACTION ITEMS (ADMIN / PROJECT MANAGER)
# ============================================================

@router.get("")
def list_action_items(
    project_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Admin: all action items.
    Project Manager / Account Manager / Member: only for
    projects they can access.
    """

    q = db.query(ActionItem)

    if project_id is not None:

        if not can_access_project(db, user, project_id):
            raise HTTPException(
                status_code=403,
                detail="You do not have access to this project",
            )

        q = q.filter(ActionItem.project_id == project_id)

    else:

        if user.role != "admin":

            allowed = accessible_project_ids(db, user)

            if not allowed:
                return []

            q = q.filter(ActionItem.project_id.in_(allowed))

    items = q.order_by(ActionItem.created_at.desc()).all()

    return [action_item_response(db, i) for i in items]


# ============================================================
# UPDATE STATUS
# ============================================================

@router.patch("/{item_id}")
def update_status(
    item_id: int,
    payload: StatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):

    item = db.get(ActionItem, item_id)

    if not item:
        raise HTTPException(status_code=404, detail="Action item not found")

    if payload.status not in ("pending", "in_progress", "done"):
        raise HTTPException(status_code=400, detail="Invalid status")

    # Only the assigned user, admin, or someone with project
    # access can update.
    is_owner = item.assigned_user_id == user.id

    has_project_access = (
        item.project_id is not None
        and can_access_project(db, user, item.project_id)
    )

    if not (is_owner or user.role == "admin" or has_project_access):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to update this task",
        )

    item.status = payload.status
    item.updated_at = datetime.now(timezone.utc)

    db.commit()

    return action_item_response(db, item)