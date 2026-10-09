from app.db.session import SessionLocal

from app.models.action_item import ActionItem
from app.models.document import Document
from app.models.meeting import Meeting
from app.models.project import Project
from app.models.user import User
from app.models.worklog import WorkLog

from app.services.ai.embeddings import embed_texts
from app.services.memory.vector_store import (
    store_chunks,
    delete_document_chunks,
)

# Qdrant "document_id" namespaces:
#   documents  -> positive ids (small)
#   meetings   -> negative ids
#   work logs  -> WORKLOG_ID_BASE + id
#   tasks      -> ACTION_ITEM_ID_BASE + id
WORKLOG_ID_BASE = 1_000_000_000
ACTION_ITEM_ID_BASE = 1_500_000_000

STATUS_LABELS = {
    "pending": "Pending (not started)",
    "in_progress": "In progress",
    "done": "Done (completed)",
}


def _store_single(point_id: int, text: str, meta: dict) -> None:
    # Embed first so a failure never wipes the old vector.
    vectors = embed_texts([text])

    if not vectors:
        raise ValueError("Embedding model returned no vectors.")

    delete_document_chunks(point_id)

    store_chunks(
        document_id=point_id,
        chunks=[text],
        vectors=vectors,
        meta=meta,
    )


def _date(value) -> str:
    return value.strftime("%Y-%m-%d") if value else "unknown"


# ============================================================
# WORK LOGS
# ============================================================

def index_worklog(worklog_id: int) -> None:
    """
    (Re)index one work log. If the row no longer exists,
    its vector is removed. Never raises.
    """

    db = SessionLocal()
    point_id = WORKLOG_ID_BASE + worklog_id

    try:
        log = db.get(WorkLog, worklog_id)

        if not log:
            delete_document_chunks(point_id)
            return

        project = db.get(Project, log.project_id)
        author = db.get(User, log.user_id)

        author_name = author.full_name if author else "Unknown"
        project_name = project.name if project else "Unknown project"

        lines = [
            f'Work log by {author_name} on {log.log_date} '
            f'for project "{project_name}".'
        ]

        if log.hours is not None:
            lines.append(f"Hours worked: {log.hours}")

        lines.append(f"What was done: {log.summary}")

        if log.technologies:
            lines.append(f"Technologies: {log.technologies}")

        if log.blockers:
            lines.append(f"Blockers: {log.blockers}")

        _store_single(
            point_id,
            "\n".join(lines),
            {
                "worklog_id": log.id,
                "project_id": log.project_id,
                "client_id": project.client_id if project else None,
                "source_type": "worklog",
                "title": f"Work log: {author_name} ({log.log_date})",
            },
        )

    except Exception as e:
        print(f"[INDEX] index_worklog({worklog_id}) failed: {e}")

    finally:
        db.close()


# ============================================================
# ACTION ITEMS (TASKS)
# ============================================================

def _assignee_text(db, item: ActionItem) -> str:

    if item.assigned_user_id and not item.needs_confirmation:
        user = db.get(User, item.assigned_user_id)
        return user.full_name if user else "Unknown"

    if item.confidence == "released":
        return (
            f"nobody right now (previously {item.assigned_name_raw}, "
            "who left the project; waiting for reassignment)"
        )

    if item.assigned_name_raw:
        return (
            "not confirmed yet "
            f"(AI suggested {item.assigned_name_raw})"
        )

    return "not assigned yet"


def _source_text(db, item: ActionItem) -> str:

    if item.meeting_id:
        meeting = db.get(Meeting, item.meeting_id)
        if meeting:
            return f'the meeting "{meeting.title}"'

    if item.document_id:
        document = db.get(Document, item.document_id)
        if document:
            return f'the document "{document.filename}"'

    return "an uploaded meeting or document"


def index_action_item(item_id: int) -> None:
    """
    (Re)index one task with its current status and assignee.
    Never raises.
    """

    db = SessionLocal()
    point_id = ACTION_ITEM_ID_BASE + item_id

    try:
        item = db.get(ActionItem, item_id)

        if not item:
            delete_document_chunks(point_id)
            return

        project = db.get(Project, item.project_id) if item.project_id else None
        project_name = project.name if project else "Unknown project"

        text = "\n".join(
            [
                f'Task for project "{project_name}": {item.description}',
                f"Status: {STATUS_LABELS.get(item.status, item.status)}",
                f"Assigned to: {_assignee_text(db, item)}",
                f"This task came from {_source_text(db, item)}.",
                f"Created on {_date(item.created_at)}, "
                f"last updated on {_date(item.updated_at)}.",
            ]
        )

        _store_single(
            point_id,
            text,
            {
                "action_item_id": item.id,
                "project_id": item.project_id,
                "client_id": project.client_id if project else None,
                "source_type": "action_item",
                "title": f"Task: {item.description[:60]}",
            },
        )

    except Exception as e:
        print(f"[INDEX] index_action_item({item_id}) failed: {e}")

    finally:
        db.close()


# ============================================================
# BACKFILL (one-time, for rows that already exist)
# ============================================================

def reindex_all_activity() -> None:

    db = SessionLocal()

    try:
        worklog_ids = [r[0] for r in db.query(WorkLog.id).all()]
        item_ids = [r[0] for r in db.query(ActionItem.id).all()]
    finally:
        db.close()

    print(
        f"[INDEX] Reindexing {len(worklog_ids)} work logs "
        f"and {len(item_ids)} tasks..."
    )

    for worklog_id in worklog_ids:
        index_worklog(worklog_id)

    for item_id in item_ids:
        index_action_item(item_id)

    print("[INDEX] Reindex complete.")