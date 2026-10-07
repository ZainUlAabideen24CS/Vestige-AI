
from datetime import datetime, timezone

from app.db.session import SessionLocal

from app.models.ingestion_job import IngestionJob
from app.models.document import Document
from app.models.meeting import Meeting
from app.models.dialogue_turn import DialogueTurn

from app.services.ai.embeddings import embed_texts
from app.services.ai.transcribe import transcribe
from app.services.ai.speaker_naming import map_speakers
from app.services.ai.llm import generate_summary

from app.services.ai.action_items import extract_action_items
from app.models.action_item import ActionItem
from app.models.project_member import ProjectMember
from app.models.project import Project
from app.models.user import User

from app.services.email_service import send_task_assigned_email

from app.services.ingestion.chunker import (
    chunk_text,
    chunk_turns,
)

from app.services.memory.vector_store import (
    store_chunks,
    delete_document_chunks,
)

# ============================================================
# ACTION ITEMS HELPER
# ============================================================

def _save_action_items(
    db,
    text: str,
    project_id: int | None,
    meeting_id: int | None,
    document_id: int | None,
    created_by: int | None,
):
    """
    Extracts and saves action items from meeting/document
    text, matching mentioned names to real user accounts
    among the project's members (Employees / Project
    Managers). Anyone else mentioned is treated as a Client
    by the AI and is never assigned a task.

    SAFETY: if more than one project member shares the same
    full name, we never auto-assign by name alone — the task
    is marked as needing confirmation so a human picks the
    correct person.
    """

    if not text or not project_id:
        return

    try:

        project = db.get(Project, project_id)

        # ----------------------------------------------------
        # Known internal team: project members + manager
        # ----------------------------------------------------

        member_rows = (
            db.query(ProjectMember.user_id)
            .filter(ProjectMember.project_id == project_id)
            .filter(ProjectMember.removed_at.is_(None))
            .all()
        )

        member_user_ids = {row[0] for row in member_rows}

        if project and project.manager_id:
            member_user_ids.add(project.manager_id)

        candidates = (
            db.query(User)
            .filter(User.id.in_(member_user_ids))
            .all()
            if member_user_ids
            else []
        )

        # ----------------------------------------------------
        # Build name -> [users] map so we can detect
        # duplicate names among this project's team.
        # ----------------------------------------------------

        name_to_users: dict[str, list[User]] = {}

        for c in candidates:
            if not c.full_name:
                continue

            key = c.full_name.strip().lower()
            name_to_users.setdefault(key, []).append(c)

        known_people = [
            {
                "name": c.full_name,
                "role": (
                    "Project Manager"
                    if project and c.id == project.manager_id
                    else "Employee"
                ),
            }
            for c in candidates
        ]

        # ----------------------------------------------------
        # Extract via Gemini
        # ----------------------------------------------------

        items = extract_action_items(
            text,
            known_people,
        )

        if not items:
            return

        for item in items:

            assigned_user_id = None
            assigned_name_raw = item.get("assigned_name")
            confidence = item.get("confidence", "low")

            if assigned_name_raw:

                matches = name_to_users.get(
                    assigned_name_raw.strip().lower(), []
                )

                if len(matches) == 1:
                    # Unambiguous: exactly one person with
                    # this name on the project.
                    assigned_user_id = matches[0].id

                elif len(matches) > 1:
                    # Ambiguous: multiple people share this
                    # name. Never guess — force confirmation.
                    assigned_user_id = None
                    confidence = "low"

            # A task "needs confirmation" when confidence is
            # low, OR when confidence is high but we still
            # could not match exactly one real user account.
            needs_confirmation = (
                confidence != "high"
                or assigned_user_id is None
            )

            action_item = ActionItem(
                description=item["description"],
                status="pending",
                project_id=project_id,
                meeting_id=meeting_id,
                document_id=document_id,
                assigned_user_id=(
                    None if needs_confirmation else assigned_user_id
                ),
                assigned_name_raw=assigned_name_raw,
                confidence=confidence,
                needs_confirmation=needs_confirmation,
                created_by=created_by,
            )

            db.add(action_item)

        db.commit()

        print(
            f"[JOBS] Saved {len(items)} action items "
            f"for project {project_id}."
        )

    except Exception as e:
        db.rollback()
        print(
            f"[JOBS] Action item extraction/save failed: {type(e).__name__}: {e}"
        )


# ============================================================
# ACTION ITEM EMAIL NOTIFICATIONS
# ============================================================

def _notify_assigned_users(
    db,
    project_id: int | None,
    meeting_id: int | None,
    document_id: int | None,
):
    """
    Sends an email to every user who was just confidently
    assigned a new action item from this specific meeting or
    document. Never raises — a broken email must not fail the
    ingestion job.
    """

    try:

        query = db.query(ActionItem).filter(
            ActionItem.assigned_user_id.isnot(None),
            ActionItem.needs_confirmation == False,
        )

        if meeting_id is not None:
            query = query.filter(ActionItem.meeting_id == meeting_id)

        if document_id is not None:
            query = query.filter(ActionItem.document_id == document_id)

        new_items = query.all()

        if not new_items:
            return

        project_name = None

        if project_id:
            project = db.get(Project, project_id)
            if project:
                project_name = project.name

        for item in new_items:

            user = db.get(User, item.assigned_user_id)

            if not user or not user.email:
                continue

            try:
                send_task_assigned_email(
                    to_email=user.email,
                    full_name=user.full_name,
                    task_description=item.description,
                    project_name=project_name,
                )

                print(
                    f"[JOBS] Sent task email to {user.email} "
                    f"for action item {item.id}."
                )

            except Exception as e:

                print(
                    f"[JOBS] Failed to send task email to "
                    f"{user.email}: {e}"
                )

    except Exception as e:

        print(
            f"[JOBS] Action item notification step failed: {e}"
        )

        
# ============================================================
# MEETING PROCESSING
# ============================================================

def process_meeting(job_id: int):
    """
    VESTIGE AI: Meeting processing pipeline.

    Flow:
        Audio
          ↓
        Gemini 3.5 Transcribe
          ↓
        Automatic speaker diarization
          ↓
        Gemini speaker-name identification
          ↓
        Save detected speaker names to Meeting.participants
          ↓
        Save DialogueTurn
          ↓
        Save original transcript
          ↓
        Generate meeting summary
          ↓
        Create RAG chunks
          ↓
        Embeddings
          ↓
        Qdrant

    Important:
        - No Groq transcription
        - No AssemblyAI
        - No translation
        - Original Urdu/English/code-switching preserved
        - Speaker count is NOT hardcoded
    """

    db = SessionLocal()
    job = None

    try:

        # =====================================================
        # 1. GET INGESTION JOB
        # =====================================================

        job = db.get(
            IngestionJob,
            job_id,
        )

        if not job:
            print(
                f"[JOBS] Ingestion job {job_id} not found."
            )
            return

        # =====================================================
        # 2. GET MEETING
        # =====================================================

        meeting = db.get(
            Meeting,
            job.meeting_id,
        )

        if not meeting:
            raise ValueError(
                f"Meeting {job.meeting_id} not found."
            )

        print(
            f"[JOBS] Processing meeting {meeting.id}"
        )

        # =====================================================
        # 3. START PROCESSING
        # =====================================================

        job.status = "processing"
        job.progress = 5
        job.error_message = None
        job.started_at = datetime.now(timezone.utc)
        db.commit()

        # =====================================================
        # 4. TRANSCRIPTION
        # =====================================================

        print(
            f"[JOBS] Starting transcription "
            f"for meeting {meeting.id}"
        )

        transcript_text, duration, segments = transcribe(
            meeting.audio_path,
            vocabulary_hint=None,
            speakers_expected=None,
        )

        # -----------------------------------------------------
        # Duration
        # -----------------------------------------------------

        if duration is not None:
            try:
                meeting.duration_seconds = int(duration)
            except Exception:
                meeting.duration_seconds = 0

        print(
            f"[JOBS] Transcription complete. "
            f"Segments: {len(segments)}"
        )

        if not segments:
            raise ValueError(
                "Gemini returned no transcription segments."
            )

        job.progress = 40
        db.commit()

        # =====================================================
        # 5. SPEAKER NAMING
        # =====================================================

        print(
            "[JOBS] Identifying speaker names..."
        )

        # Keep the original participants as candidates/input
        # for the speaker naming system.
        original_participants = (
            meeting.participants
            or ""
        ).strip()

        speaker_mapping = map_speakers(
            db,
            segments,
            original_participants,
        )

        print(
            f"[JOBS] Speaker mapping: "
            f"{speaker_mapping}"
        )

        # =====================================================
        # 5B. SAVE DETECTED SPEAKER NAMES TO MEETING
        # =====================================================

        """
        IMPORTANT:

        Previously, the frontend was showing detected names
        because meeting_response() was dynamically reading
        DialogueTurn.

        But Meeting.participants in SQL Server still contained
        the names entered manually during upload.

        This block permanently updates:

            Meeting.participants

        with the names returned by speaker_mapping.
        """

        detected_speaker_names = []

        if isinstance(speaker_mapping, dict):

            for speaker_label, speaker_info in speaker_mapping.items():

                if not isinstance(speaker_info, dict):
                    continue

                detected_name = (
                    speaker_info.get("name")
                    or ""
                ).strip()

                if not detected_name:
                    continue

                # Avoid duplicate names.
                if detected_name not in detected_speaker_names:
                    detected_speaker_names.append(
                        detected_name
                    )

        if detected_speaker_names:

            meeting.participants = ", ".join(
                detected_speaker_names
            )

            db.commit()
            db.refresh(meeting)

            print(
                "[JOBS] Meeting participants updated "
                "with detected speaker names: "
                f"{meeting.participants}"
            )

        else:

            print(
                "[JOBS] No detected speaker names returned. "
                "Keeping existing participants: "
                f"{meeting.participants}"
            )

        job.progress = 55
        db.commit()

        # =====================================================
        # 6. DELETE OLD DIALOGUE TURNS
        # =====================================================

        print(
            "[JOBS] Removing previous dialogue turns..."
        )

        db.query(
            DialogueTurn
        ).filter(
            DialogueTurn.meeting_id == meeting.id
        ).delete(
            synchronize_session=False
        )

        db.commit()

        # =====================================================
        # 7. SAVE DIALOGUE TURNS
        # =====================================================

        readable_transcript = []
        rag_turns = []
        saved_turn_count = 0

        for i, seg in enumerate(segments):

            # -------------------------------------------------
            # Speaker label
            # -------------------------------------------------

            speaker_label = (
                seg.get("speaker_label")
                or f"SPEAKER_{i:02d}"
            )

            # -------------------------------------------------
            # Speaker mapping
            # -------------------------------------------------

            speaker_info = speaker_mapping.get(
                speaker_label,
                {},
            )

            if not isinstance(speaker_info, dict):
                speaker_info = {}

            speaker_name = (
                speaker_info.get("name")
                or ""
            ).strip()

            # -------------------------------------------------
            # Final fallback
            # -------------------------------------------------

            if not speaker_name:

                existing_speaker_numbers = []

                for mapping in speaker_mapping.values():

                    if not isinstance(mapping, dict):
                        continue

                    name = (
                        mapping.get("name")
                        or ""
                    ).strip()

                    if name.lower().startswith("speaker "):

                        try:
                            number = int(
                                name.split()[-1]
                            )

                            existing_speaker_numbers.append(
                                number
                            )

                        except Exception:
                            pass

                next_number = 1

                while next_number in existing_speaker_numbers:
                    next_number += 1

                speaker_name = (
                    f"Speaker {next_number}"
                )

            # -------------------------------------------------
            # Original text
            # -------------------------------------------------

            original_text = (
                seg.get("text")
                or ""
            ).strip()

            if not original_text:
                continue

            # -------------------------------------------------
            # Timestamp
            # -------------------------------------------------

            start_time = seg.get(
                "start",
                0.0,
            )

            end_time = seg.get(
                "end",
                0.0,
            )

            try:
                start_time = float(
                    start_time or 0.0
                )
            except Exception:
                start_time = 0.0

            try:
                end_time = float(
                    end_time or 0.0
                )
            except Exception:
                end_time = 0.0

            # -------------------------------------------------
            # Save DialogueTurn
            # -------------------------------------------------

            turn = DialogueTurn(
                meeting_id=meeting.id,
                turn_order=i,
                speaker_label=speaker_label,
                speaker_name=speaker_name,

                # ---------------------------------------------
                # ORIGINAL LANGUAGE
                # ---------------------------------------------

                text=original_text,

                # ---------------------------------------------
                # NO TRANSLATION
                # ---------------------------------------------

                text_en=None,

                # ---------------------------------------------
                # TIMESTAMPS
                # ---------------------------------------------

                start_time=start_time,
                end_time=end_time,
            )

            db.add(turn)

            saved_turn_count += 1

            # -------------------------------------------------
            # UI transcript
            # -------------------------------------------------

            readable_transcript.append(
                f"{speaker_name}: "
                f"{original_text}"
            )

            # -------------------------------------------------
            # RAG
            # -------------------------------------------------

            rag_turns.append(
                {
                    "speaker_name": speaker_name,
                    "text_en": original_text,
                }
            )

        print(
            f"[JOBS] Saved {saved_turn_count} dialogue turns."
        )

        if saved_turn_count == 0:
            raise ValueError(
                "No valid dialogue turns were produced."
            )

        db.commit()

        # =====================================================
        # 8. SAVE MEETING TRANSCRIPT
        # =====================================================

        meeting.transcript = (
            "\n\n".join(
                readable_transcript
            )
        )

        db.commit()

        print(
            "[JOBS] Original transcript saved."
        )

        job.progress = 65
        db.commit()

        # =====================================================
        # 8B. GENERATE MEETING SUMMARY
        # =====================================================

        print(
            "[JOBS] Generating meeting summary..."
        )

        try:

            meeting.summary = generate_summary(
                meeting.transcript,
                title=meeting.title,
            )

        except Exception as e:

            print(
                f"[JOBS] Summary generation failed: {e}"
            )

            meeting.summary = None

        db.commit()

        job.progress = 70
        db.commit()

                # =====================================================
        # 8C. EXTRACT ACTION ITEMS
        # =====================================================

        print(
            "[JOBS] Extracting action items..."
        )

        _save_action_items(
            db,
            text=meeting.transcript,
            project_id=meeting.project_id,
            meeting_id=meeting.id,
            document_id=None,
            created_by=meeting.uploaded_by,
        )

        _notify_assigned_users(
            db,
            project_id=meeting.project_id,
            meeting_id=meeting.id,
            document_id=None,
        )

        # =====================================================
        # 9. CREATE RAG CHUNKS
        # =====================================================

        print(
            "[JOBS] Creating RAG chunks..."
        )

        chunks = chunk_turns(
            rag_turns
        )

        if not chunks:

            print(
                "[JOBS] No chunks generated."
            )

        else:

            print(
                f"[JOBS] Generated "
                f"{len(chunks)} RAG chunks."
            )

            job.progress = 75
            db.commit()

            # =================================================
            # 10. EMBEDDINGS
            # =================================================

            print(
                f"[JOBS] Embedding "
                f"{len(chunks)} chunks..."
            )

            vectors = embed_texts(
                chunks
            )

            if not vectors:
                raise ValueError(
                    "Embedding model returned no vectors."
                )

            if len(vectors) != len(chunks):
                raise ValueError(
                    "Number of vectors does not match "
                    "number of chunks."
                )

            # =================================================
            # 11. QDRANT
            # =================================================

            # Negative IDs are used for meetings so they
            # don't collide with document IDs.

            document_id = -meeting.id

            print(
                f"[JOBS] Removing old Qdrant chunks "
                f"for meeting {meeting.id}..."
            )

            delete_document_chunks(
                document_id
            )

            print(
                f"[JOBS] Storing "
                f"{len(chunks)} chunks in Qdrant..."
            )

            store_chunks(
                document_id=document_id,
                chunks=chunks,
                vectors=vectors,
                meta={
                    "meeting_id": meeting.id,
                    "project_id": meeting.project_id,
                    "source_type": "meeting",
                },
            )

            print(
                "[JOBS] Qdrant storage complete."
            )

        # =====================================================
        # 12. COMPLETE JOB
        # =====================================================

        job.progress = 100
        job.status = "done"

        job.finished_at = (
            datetime.now(timezone.utc)
        )

        db.commit()

        print(
            f"[JOBS] Meeting {meeting.id} "
            f"processed successfully."
        )

    except Exception as e:

        # -----------------------------------------------------
        # Rollback
        # -----------------------------------------------------

        db.rollback()

        print(
            f"[JOBS] process_meeting failed: "
            f"{type(e).__name__}: {e}"
        )

        # -----------------------------------------------------
        # Mark job as failed
        # -----------------------------------------------------

        try:

            failed_job = db.get(
                IngestionJob,
                job_id,
            )

            if failed_job:

                failed_job.status = "failed"

                failed_job.error_message = (
                    str(e)[:500]
                )

                db.commit()

        except Exception as commit_error:

            print(
                f"[JOBS] Could not update failed job: "
                f"{commit_error}"
            )

    finally:

        db.close()


# ============================================================
# DOCUMENT PROCESSING
# ============================================================

def process_document(job_id: int):
    """
    VESTIGE AI: Processes uploaded text documents.

    Flow:
        Document
          ↓
        Read text
          ↓
        Generate summary
          ↓
        Chunk
          ↓
        Embeddings
          ↓
        Qdrant
    """

    db = SessionLocal()

    try:

        # =====================================================
        # GET JOB
        # =====================================================

        job = db.get(
            IngestionJob,
            job_id,
        )

        if not job:
            return

        # =====================================================
        # GET DOCUMENT
        # =====================================================

        doc = db.get(
            Document,
            job.document_id,
        )

        if not doc:
            raise ValueError(
                f"Document {job.document_id} not found."
            )

        # =====================================================
        # START
        # =====================================================

        job.status = "processing"
        job.progress = 10
        job.started_at = datetime.now(timezone.utc)

        db.commit()

        print(
            f"[JOBS] Processing document {doc.id}"
        )

        # =====================================================
        # READ FILE
        # =====================================================

        with open(
            doc.file_path,
            "r",
            encoding="utf-8",
            errors="ignore",
        ) as f:

            text = f.read()

        text = text.strip()

        if not text:
            raise ValueError(
                "Document contains no readable text."
            )

        doc.extracted_text = text

        job.progress = 35
        db.commit()

        # =====================================================
        # GENERATE DOCUMENT SUMMARY
        # =====================================================

        print(
            "[JOBS] Generating document summary..."
        )

        try:

            doc.summary = generate_summary(
                text,
                title=doc.filename,
            )

        except Exception as e:

            print(
                f"[JOBS] Summary generation failed: {e}"
            )

            doc.summary = None

        db.commit()

                # =====================================================
        # EXTRACT ACTION ITEMS
        # =====================================================

        print(
            "[JOBS] Extracting action items..."
        )

        _save_action_items(
            db,
            text=text,
            project_id=doc.project_id,
            meeting_id=None,
            document_id=doc.id,
            created_by=doc.uploaded_by,
        )

        _notify_assigned_users(
            db,
            project_id=doc.project_id,
            meeting_id=None,
            document_id=doc.id,
        )

        # =====================================================
        # CHUNK
        # =====================================================

        print(
            "[JOBS] Creating document chunks..."
        )

        chunks = chunk_text(
            text
        )

        if not chunks:
            raise ValueError(
                "No chunks generated from document."
            )

        print(
            f"[JOBS] Generated "
            f"{len(chunks)} document chunks."
        )

        job.progress = 55
        db.commit()

        # =====================================================
        # EMBEDDINGS
        # =====================================================

        print(
            f"[JOBS] Embedding "
            f"{len(chunks)} document chunks..."
        )

        vectors = embed_texts(
            chunks
        )

        if not vectors:
            raise ValueError(
                "Embedding model returned no vectors."
            )

        if len(vectors) != len(chunks):
            raise ValueError(
                "Number of vectors does not match "
                "number of document chunks."
            )

        job.progress = 75
        db.commit()

        # =====================================================
        # QDRANT
        # =====================================================

        delete_document_chunks(
            doc.id
        )

        store_chunks(
            document_id=doc.id,
            chunks=chunks,
            vectors=vectors,
            meta={
                "client_id": doc.client_id,
                "project_id": doc.project_id,
                "source_type": "document",
            },
        )

        print(
            "[JOBS] Document Qdrant storage complete."
        )

        # =====================================================
        # SAVE CHUNK COUNT
        # =====================================================

        doc.chunk_count = len(
            chunks
        )

        # =====================================================
        # DONE
        # =====================================================

        job.status = "done"
        job.progress = 100

        db.commit()

        print(
            f"[JOBS] Document {doc.id} "
            f"processed successfully."
        )

    except Exception as e:

        db.rollback()

        print(
            f"[JOBS] process_document failed: "
            f"{type(e).__name__}: {e}"
        )

        try:

            failed_job = db.get(
                IngestionJob,
                job_id,
            )

            if failed_job:

                failed_job.status = "failed"

                failed_job.error_message = (
                    str(e)[:500]
                )

                db.commit()

        except Exception as commit_error:

            print(
                f"[JOBS] Could not update failed document job: "
                f"{commit_error}"
            )

    finally:

        db.close()


# ============================================================
# RE-EMBED MEETING
# ============================================================

def reembed_meeting(meeting_id: int):
    """
    Refresh Qdrant vectors after speaker names are changed
    from the UI.

    Uses the original transcript.
    No translation.
    """

    db = SessionLocal()

    try:

        # =====================================================
        # GET MEETING
        # =====================================================

        meeting = db.get(
            Meeting,
            meeting_id,
        )

        if not meeting:
            raise ValueError(
                f"Meeting {meeting_id} not found."
            )

        # =====================================================
        # GET DIALOGUE TURNS
        # =====================================================

        rows = (
            db.query(
                DialogueTurn
            )
            .filter(
                DialogueTurn.meeting_id
                == meeting_id
            )
            .order_by(
                DialogueTurn.turn_order
            )
            .all()
        )

        if not rows:

            print(
                f"[JOBS] No dialogue turns found "
                f"for meeting {meeting_id}"
            )

            return

        turns = []

        for row in rows:

            speaker_name = (
                row.speaker_name
                or row.speaker_label
                or "Speaker"
            )

            original_text = (
                row.text
                or ""
            ).strip()

            if not original_text:
                continue

            turns.append(
                {
                    "speaker_name": speaker_name,

                    # -------------------------------------------------
                    # IMPORTANT:
                    # Always prefer ORIGINAL transcript.
                    #
                    # text_en is intentionally ignored because
                    # transcription currently does not translate.
                    # -------------------------------------------------

                    "text_en": original_text,
                }
            )

        if not turns:

            print(
                f"[JOBS] No usable transcript text "
                f"for meeting {meeting_id}"
            )

            return

        # =====================================================
        # CHUNK
        # =====================================================

        chunks = chunk_turns(
            turns
        )

        if not chunks:

            print(
                f"[JOBS] No chunks generated "
                f"for meeting {meeting_id}"
            )

            return

        print(
            f"[JOBS] Re-embedding meeting "
            f"{meeting_id}: "
            f"{len(chunks)} chunks"
        )

        # =====================================================
        # EMBEDDINGS
        # =====================================================

        vectors = embed_texts(
            chunks
        )

        if not vectors:
            raise ValueError(
                "Embedding model returned no vectors."
            )

        if len(vectors) != len(chunks):
            raise ValueError(
                "Number of vectors does not match "
                "number of chunks."
            )

        # =====================================================
        # QDRANT
        # =====================================================

        document_id = -meeting_id

        delete_document_chunks(
            document_id
        )

        store_chunks(
            document_id=document_id,
            chunks=chunks,
            vectors=vectors,
            meta={
                "meeting_id": meeting_id,
                "project_id": meeting.project_id,
                "source_type": "meeting",
            },
        )

        print(
            f"[JOBS] Re-embedded meeting "
            f"{meeting_id} successfully."
        )

    except Exception as e:

        print(
            f"[JOBS] reembed_meeting failed: "
            f"{type(e).__name__}: {e}"
        )

        raise

    finally:

        db.close() 
