from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.deps import get_db, get_current_user, require_roles
from app.core.security import hash_password
from app.models.user import User
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.schemas.user import UserOut, AdminCreateUser
from app.services.email_service import send_welcome_email
from app.services.task_handover import release_open_tasks
from app.services.memory.indexing import index_action_item

router = APIRouter(prefix="/users", tags=["users"])

ALLOWED_ROLES = {"admin", "manager", "employee"}


class RoleUpdate(BaseModel):
    role: str


@router.get("", response_model=list[UserOut])
def list_users(
    role: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(User).filter(User.is_active == True)
    if role:
        query = query.filter(User.role == role)
    return query.order_by(User.full_name).all()


# ============================================================
# ADMIN: CREATE USER (with temporary password)
# ============================================================

@router.post("", response_model=UserOut, status_code=201)
def create_user(
    payload: AdminCreateUser,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    if payload.role not in ALLOWED_ROLES:
        raise HTTPException(400, f"Role must be one of: {', '.join(sorted(ALLOWED_ROLES))}")

    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(400, "Email already registered")

    if len(payload.temporary_password) < 8:
        raise HTTPException(400, "Temporary password must be at least 8 characters")

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.temporary_password),
        role=payload.role,
        must_reset_password=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    try:
        send_welcome_email(user.email, user.full_name, payload.temporary_password)
    except Exception as e:
        # User is still created even if the email fails to send --
        # the admin can share the temp password manually if needed.
        print(f"[users] Failed to send welcome email: {e}")

    return user


@router.patch("/{user_id}/role", response_model=UserOut)
def update_role(
    user_id: int,
    payload: RoleUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    if payload.role not in ALLOWED_ROLES:
        raise HTTPException(400, f"Role must be one of: {', '.join(sorted(ALLOWED_ROLES))}")

    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "User not found")

    if target.id == admin.id and payload.role != "admin":
        raise HTTPException(400, "You cannot remove your own admin role")

    target.role = payload.role
    db.commit()
    db.refresh(target)
    return target

@router.patch("/{user_id}/deactivate")
def deactivate_user(
    user_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    """
    Employee left the company. Blocks login immediately, removes
    them from every project (all search access ends), and moves
    their open tasks to "Needs Your Review".
    """

    target = db.get(User, user_id)

    if not target:
        raise HTTPException(404, "User not found")

    if target.id == admin.id:
        raise HTTPException(400, "You cannot deactivate yourself")

    if not target.is_active:
        raise HTTPException(400, "User is already inactive")

    managed_projects = [
        {"id": p.id, "name": p.name}
        for p in db.query(Project.id, Project.name)
        .filter(Project.manager_id == target.id)
        .all()
    ]

    target.is_active = False
    target.reset_token = None
    target.reset_token_expires = None

    now = datetime.utcnow()

    memberships = (
        db.query(ProjectMember)
        .filter(ProjectMember.user_id == user_id)
        .filter(ProjectMember.removed_at.is_(None))
        .all()
    )

    for membership in memberships:
        membership.removed_at = now

    released_ids = release_open_tasks(db, user_id)

    db.commit()

    for task_id in released_ids:
        background.add_task(index_action_item, task_id)

    return {
        "message": "User deactivated",
        "user_id": user_id,
        "projects_removed_from": len(memberships),
        "tasks_released": len(released_ids),
        # If this person managed projects, assign a new manager.
        "manages_projects": managed_projects,
    }