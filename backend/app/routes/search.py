import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import get_db, get_current_user, require_roles
from app.core.permission import accessible_project_ids
from app.models.user import User
from app.models.document import Document
from app.models.meeting import Meeting
from app.services.memory.retriever import answer_question
from app.services.memory.indexing import reindex_all_activity
from app.schemas.search import (
    AskRequest,
    AskResponse,
    SearchResponse,
    SearchHit,
)

router = APIRouter(prefix="/search", tags=["search"])


def resolve_source_names(db: Session, hits: list[dict]):
    start = time.perf_counter()

    doc_ids = {
        h["document_id"]
        for h in hits
        if h["document_id"] and h["document_id"] > 0
    }

    meet_ids = {
        abs(h["document_id"])
        for h in hits
        if h["document_id"] and h["document_id"] < 0
    }

    names = {}

    if doc_ids:
        docs = (
            db.query(Document.id, Document.filename)
            .filter(Document.id.in_(doc_ids))
            .all()
        )

        for d in docs:
            names[d.id] = d.filename

    if meet_ids:
        meets = (
            db.query(Meeting.id, Meeting.title)
            .filter(Meeting.id.in_(meet_ids))
            .all()
        )

        for m in meets:
            names[-m.id] = m.title

    elapsed = time.perf_counter() - start
    print(f"[TIMER] resolve_source_names: {elapsed:.3f}s")

    return names


@router.post("/ask", response_model=AskResponse)
def ask(
    payload: AskRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    total_start = time.perf_counter()

    print("\n" + "=" * 60)
    print("[TIMER] /search/ask START")
    print(f"[TIMER] Question: {payload.question}")

    # ---------------------------------------------------------
    # Permission check
    # ---------------------------------------------------------

    start = time.perf_counter()

    allowed = accessible_project_ids(db, user)

    print(
        f"[TIMER] accessible_project_ids: "
        f"{time.perf_counter() - start:.3f}s"
    )

    if payload.project_id and allowed is not None:
        if payload.project_id not in allowed:
            raise HTTPException(
                status_code=403,
                detail="No access to this project",
            )

    # ---------------------------------------------------------
    # Main RAG / AI pipeline
    # ---------------------------------------------------------

    start = time.perf_counter()

    result = answer_question(
        payload.question,
        client_id=payload.client_id,
        project_id=payload.project_id,
        allowed_projects=allowed,
    )

    print(
        f"[TIMER] answer_question TOTAL: "
        f"{time.perf_counter() - start:.3f}s"
    )

    # ---------------------------------------------------------
    # Resolve source names
    # ---------------------------------------------------------

    names = resolve_source_names(db, result["sources"])

    # ---------------------------------------------------------
    # Build response
    # ---------------------------------------------------------

    start = time.perf_counter()

    sources = [
        SearchHit(
            text=s["text"],
            document_id=s["document_id"],
            chunk_index=s["chunk_index"],
            client_id=s["client_id"],
            project_id=s["project_id"],
            score=s["score"],
            filename=names.get(s["document_id"]) or s.get("filename"),
        )
        for s in result["sources"]
    ]

    response = AskResponse(
        question=payload.question,
        answer=result["answer"],
        sources=sources,
    )

    print(
        f"[TIMER] response construction: "
        f"{time.perf_counter() - start:.3f}s"
    )

    total_elapsed = time.perf_counter() - total_start

    print(f"[TIMER] TOTAL /search/ask: {total_elapsed:.3f}s")
    print("=" * 60 + "\n")

    return response

@router.post("/reindex-activity")
def reindex_activity(
    background: BackgroundTasks,
    admin: User = Depends(require_roles("admin")),
):
    """One-time: index all existing work logs and tasks."""
    background.add_task(reindex_all_activity)
    return {"status": "started"}