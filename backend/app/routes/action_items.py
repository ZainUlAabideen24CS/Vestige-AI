from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import get_db, get_current_user
from app.core.permission import (
    accessible_project_ids,
    can_manage_project_members,
)

from app.models.user import User
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.action_item import ActionItem
from app.services.memory.indexing import index_action_item
from app.services.task_notifications import notify_task_assigned


router = APIRouter(
    prefix="/action-items",
    tags=["action-items"],
)


class StatusUpdate(BaseModel):
    status: str  # pending | in_progress | done


class ConfirmAssignment(BaseModel):
    assigned_user_id: int


def action_item_response(db: Session, item: ActionItem):

    assigned_name = None

    if item.assigned_user_id:
        assigned_user = db.get(User, item.assigned_user_id)
        if assigned_user:
            assigned_name = assigned_user.full_name

    if not assigned_name:
        assigned_name = item.assigned_name_raw

    project_name = None

    if item.project_id:
        from app.models.project import Project
        project = db.get(Project, item.project_id)
        if project:
            project_name = project.name

    return {
        "id": item.id,
        "description": item.description,
        "status": item.status,
        "project_id": item.project_id,
        "project_name": project_name,
        "meeting_id": item.meeting_id,
        "document_id": item.document_id,
        "assigned_user_id": item.assigned_user_id,
        "assigned_name": assigned_name,
        "confidence": item.confidence,
        "needs_confirmation": item.needs_confirmation,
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
    Returns action items confidently assigned to the current
    user. Items still awaiting confirmation are not shown
    here.
    """

    items = (
        db.query(ActionItem)
        .filter(ActionItem.assigned_user_id == user.id)
        .filter(ActionItem.needs_confirmation == False)
        .order_by(ActionItem.created_at.desc())
        .all()
    )

    return [action_item_response(db, i) for i in items]


# ============================================================
# ALL ACTION ITEMS (ADMIN / PROJECT MANAGER ONLY)
# ============================================================

@router.get("")
def list_action_items(
    project_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Admin: all action items.
    Project Manager: items only for projects they manage.
    Employees do not get this list (they use /action-items/mine).
    """

    q = db.query(ActionItem)

    if project_id is not None:

        if not can_manage_project_members(db, user, project_id):
            raise HTTPException(
                status_code=403,
                detail="You do not have access to this project's tasks",
            )

        q = q.filter(ActionItem.project_id == project_id)

    else:

        if user.role != "admin":

            allowed = accessible_project_ids(db, user) or []

            manageable = [
                pid for pid in allowed
                if can_manage_project_members(db, user, pid)
            ]

            if not manageable:
                return []

            q = q.filter(ActionItem.project_id.in_(manageable))

    items = q.order_by(ActionItem.created_at.desc()).all()

    return [action_item_response(db, i) for i in items]


# ============================================================
# NEEDS CONFIRMATION (ADMIN / PROJECT MANAGER)
# ============================================================

@router.get("/needs-confirmation")
def list_needs_confirmation(
    project_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """
    Tasks the AI could not confidently assign. Only visible
    to people who can manage the relevant project (Admin or
    Project Manager).
    """
    q = db.query(ActionItem).filter(
        ActionItem.needs_confirmation == True
    )

    if project_id is not None:

        if not can_manage_project_members(db, user, project_id):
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

            # Only projects this user can actually manage.
            manageable = [
                pid for pid in allowed
                if can_manage_project_members(db, user, pid)
            ]

            if not manageable:
                return []

            q = q.filter(ActionItem.project_id.in_(manageable))

    items = q.order_by(ActionItem.created_at.desc()).all()

    return [action_item_response(db, i) for i in items]


# ============================================================
# CONFIRM ASSIGNMENT (ADMIN / PROJECT MANAGER)
# ============================================================

def _is_active_team_member(db: Session, project_id: int, user_id: int) -> bool:
    project = db.get(Project, project_id)

    if project and project.manager_id == user_id:
        return True

    return (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id)
        .filter(ProjectMember.user_id == user_id)
        .filter(ProjectMember.removed_at.is_(None))
        .first()
        is not None
    )


@router.patch("/{item_id}/confirm")
def confirm_assignment(
    item_id: int,
    payload: ConfirmAssignment,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):

    item = db.get(ActionItem, item_id)

    if not item:
        raise HTTPException(status_code=404, detail="Action item not found")

    if not item.project_id or not can_manage_project_members(
        db, user, item.project_id
    ):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to confirm this task",
        )

    assigned_user = db.get(User, payload.assigned_user_id)

    if not assigned_user or not assigned_user.is_active:
        raise HTTPException(status_code=400, detail="User not found or inactive")

    if not _is_active_team_member(db, item.project_id, assigned_user.id):
        raise HTTPException(
            status_code=400,
            detail="This user is not an active member of the project",
        )

    # Email only when the owner really changes (or the task was
    # still waiting for an owner), so re-confirming the same person
    # does not send a second email.
    should_notify = (
        item.needs_confirmation
        or item.assigned_user_id != assigned_user.id
    )

    item.assigned_user_id = payload.assigned_user_id
    item.needs_confirmation = False
    item.confidence = "confirmed"
    item.assigned_by = user.id
    item.updated_at = datetime.now(timezone.utc)

    db.commit()

    background.add_task(index_action_item, item.id)

    if should_notify:
        background.add_task(notify_task_assigned, item.id)

    return action_item_response(db, item)

# ============================================================
# UPDATE STATUS
# ============================================================

@router.patch("/{item_id}")
def update_status(
    item_id: int,
    payload: StatusUpdate,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):

    item = db.get(ActionItem, item_id)

    if not item:
        raise HTTPException(status_code=404, detail="Action item not found")

    if payload.status not in ("pending", "in_progress", "done"):
        raise HTTPException(status_code=400, detail="Invalid status")

    is_owner = item.assigned_user_id == user.id

    is_project_manager = (
        item.project_id is not None
        and can_manage_project_members(db, user, item.project_id)
    )

    if not (is_owner or user.role == "admin" or is_project_manager):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to update this task",
        )

    item.status = payload.status
    item.updated_at = datetime.now(timezone.utc)

    db.commit()

    background.add_task(index_action_item, item.id)

    return action_item_response(db, item)