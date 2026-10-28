from app.db.session import SessionLocal

from app.models.action_item import ActionItem
from app.models.project import Project
from app.models.user import User

from app.services.email_service import send_task_assigned_email


def notify_task_assigned(item_id: int) -> None:
    """
    Emails the person a task is currently assigned to.

    Runs in the background after the request has finished, so it
    opens its own database session. Never raises: a broken email
    must not break confirming a task.
    """

    db = SessionLocal()

    try:

        item = db.get(ActionItem, item_id)

        if not item or not item.assigned_user_id or item.needs_confirmation:
            return

        user = db.get(User, item.assigned_user_id)

        if not user or not user.email or not user.is_active:
            return

        project_name = None

        if item.project_id:
            project = db.get(Project, item.project_id)
            if project:
                project_name = project.name

        send_task_assigned_email(
            to_email=user.email,
            full_name=user.full_name,
            task_description=item.description,
            project_name=project_name,
        )

        print(
            f"[NOTIFY] Sent task email to {user.email} "
            f"for action item {item.id}."
        )

    except Exception as e:

        print(
            f"[NOTIFY] Failed to send task email for "
            f"action item {item_id}: {e}"
        )

    finally:

        db.close()