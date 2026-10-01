import time

from app.services.ai.embeddings import embed_query
from app.services.ai.llm import generate_answer
from app.services.ai.reranker import rerank
from app.services.memory.vector_store import search


def _add_relevance(hits: list[dict]) -> list[dict]:
    """
    Cross-encoder rerank scores are raw, unbounded logits.
    This converts them into an intuitive 0-100 relevance number.

    This only affects the displayed relevance value.
    Ranking order is already decided by rerank_score.
    """
    if not hits:
        return hits

    scores = [h.get("rerank_score", 0.0) for h in hits]
    hi, lo = max(scores), min(scores)
    spread = hi - lo

    for h in hits:
        if spread <= 0:
            h["relevance"] = 90
        else:
            normalized = (
                h.get("rerank_score", 0.0) - lo
            ) / spread

            h["relevance"] = round(40 + normalized * 60)

    return hits


def answer_question(
    question: str,
    client_id: int | None = None,
    project_id: int | None = None,
    top_k: int = 4,
    allowed_projects: list[int] | None = None,
) -> dict:

    total_start = time.perf_counter()

    print("\n" + "-" * 60)
    print("[SEARCH TIMER] answer_question START")
    print(f"[SEARCH TIMER] Question: {question}")

    # =========================================================
    # 1. EMBEDDING
    # =========================================================

    start = time.perf_counter()

    vector = embed_query(question)

    embedding_time = time.perf_counter() - start

    print(
        f"[SEARCH TIMER] embed_query: "
        f"{embedding_time:.3f}s"
    )

    # =========================================================
    # 2. QDRANT SEARCH
    # =========================================================

    start = time.perf_counter()

    hits = search(
        vector,
        limit=15,
        client_id=client_id,
        project_id=project_id,
        allowed_projects=allowed_projects,
    )

    qdrant_time = time.perf_counter() - start

    print(
        f"[SEARCH TIMER] Qdrant search: "
        f"{qdrant_time:.3f}s"
    )

    print(
        f"[SEARCH TIMER] Qdrant hits: "
        f"{len(hits)}"
    )

    # =========================================================
    # NO RESULTS
    # =========================================================

    if not hits:
        total_time = time.perf_counter() - total_start

        print(
            f"[SEARCH TIMER] TOTAL: "
            f"{total_time:.3f}s"
        )
        print("-" * 60 + "\n")

        return {
            "answer": (
                "I don't have enough information in this "
                "project's context to answer that."
            ),
            "sources": [],
        }

    # =========================================================
    # 3. CROSS-ENCODER RERANK
    # =========================================================

    start = time.perf_counter()

    relevant = rerank(
        question,
        hits,
        top_k=top_k,
    )

    rerank_time = time.perf_counter() - start

    print(
        f"[SEARCH TIMER] Rerank: "
        f"{rerank_time:.3f}s"
    )

    print(
        f"[SEARCH TIMER] Reranked results: "
        f"{len(relevant)}"
    )

    # =========================================================
    # 4. RELEVANCE CALCULATION
    # =========================================================

    start = time.perf_counter()

    relevant = _add_relevance(relevant)

    relevance_time = time.perf_counter() - start

    print(
        f"[SEARCH TIMER] _add_relevance: "
        f"{relevance_time:.3f}s"
    )

    # =========================================================
    # 5. GEMINI
    # =========================================================

    start = time.perf_counter()

    answer = generate_answer(
        question,
        [h["text"] for h in relevant],
    )

    gemini_time = time.perf_counter() - start

    print(
        f"[SEARCH TIMER] generate_answer/Gemini: "
        f"{gemini_time:.3f}s"
    )

    # =========================================================
    # TOTAL
    # =========================================================

    total_time = time.perf_counter() - total_start

    print(
        f"[SEARCH TIMER] TOTAL answer_question: "
        f"{total_time:.3f}s"
    )

    print(
        "[SEARCH TIMER] Breakdown:"
    )

    print(
        f"  Embedding : {embedding_time:.3f}s"
    )

    print(
        f"  Qdrant    : {qdrant_time:.3f}s"
    )

    print(
        f"  Rerank    : {rerank_time:.3f}s"
    )

    print(
        f"  Relevance : {relevance_time:.3f}s"
    )

    print(
        f"  Gemini    : {gemini_time:.3f}s"
    )

    print(
        f"  TOTAL     : {total_time:.3f}s"
    )

    print("-" * 60 + "\n")

    return {
        "answer": answer,
        "sources": relevant,
    }