import queue
import threading
import traceback

# ============================================================
# GLOBAL QUEUE
# ============================================================
#
# All ingestion jobs (documents, meetings, re-embeds) go
# through this single queue. A single worker thread processes
# them one at a time, in the order they were uploaded.
#
# This prevents multiple heavy AI jobs (transcription,
# embeddings, Gemini calls) from running concurrently and
# overwhelming the server's limited CPU.
#
# ============================================================

_job_queue: "queue.Queue[tuple[str, int]]" = queue.Queue()

_worker_started = False
_worker_lock = threading.Lock()


def _worker_loop():
    """
    Runs forever in a background thread, processing one
    ingestion job at a time.
    """

    # Imported here (not at module top) to avoid circular
    # imports between job_queue and jobs.
    from app.services.jobs import (
        process_document,
        process_meeting,
        reembed_meeting,
    )

    while True:

        kind, job_id = _job_queue.get()

        try:
            print(
                f"[QUEUE] Starting {kind} job: {job_id} "
                f"(remaining in queue: {_job_queue.qsize()})"
            )

            if kind == "document":
                process_document(job_id)

            elif kind == "meeting":
                process_meeting(job_id)

            elif kind == "reembed":
                reembed_meeting(job_id)

            else:
                print(
                    f"[QUEUE] Unknown job kind: {kind}"
                )

            print(
                f"[QUEUE] Finished {kind} job: {job_id}"
            )

        except Exception as e:

            print(
                f"[QUEUE] Job {kind}:{job_id} raised an "
                f"unhandled error: {e}"
            )

            traceback.print_exc()

        finally:

            _job_queue.task_done()


def start_worker():
    """
    Starts the single background worker thread that processes
    ingestion jobs one at a time, in the order they were
    uploaded.

    Safe to call multiple times; only starts once.
    """

    global _worker_started

    with _worker_lock:

        if _worker_started:
            return

        thread = threading.Thread(
            target=_worker_loop,
            daemon=True,
            name="ingestion-job-worker",
        )

        thread.start()

        _worker_started = True

        print(
            "[QUEUE] Ingestion job worker started."
        )


def enqueue_job(kind: str, job_id: int):
    """
    Adds a job to the processing queue.

    kind: "document" | "meeting" | "reembed"
    job_id: the IngestionJob.id (or meeting_id for reembed)
    """

    _job_queue.put(
        (kind, job_id)
    )

    print(
        f"[QUEUE] Enqueued {kind} job: {job_id} "
        f"(queue size: {_job_queue.qsize()})"
    )


def queue_size() -> int:
    return _job_queue.qsize()