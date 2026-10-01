import time

from sentence_transformers import CrossEncoder


MODEL_NAME = "BAAI/bge-reranker-v2-m3"

_model = None


def get_reranker():
    global _model

    start = time.perf_counter()

    if _model is None:
        print(
            "[RERANKER TIMER] Loading model...",
            flush=True,
        )

        _model = CrossEncoder(MODEL_NAME)

        print(
            "[RERANKER TIMER] Model loaded",
            flush=True,
        )

    elapsed = time.perf_counter() - start

    print(
        f"[RERANKER TIMER] get_reranker: "
        f"{elapsed:.3f}s",
        flush=True,
    )

    return _model


def rerank(
    question: str,
    hits: list[dict],
    top_k: int = 5,
) -> list[dict]:

    if not hits:
        return []

    total_start = time.perf_counter()

    print(
        f"[RERANKER TIMER] START - "
        f"hits={len(hits)}, top_k={top_k}",
        flush=True,
    )

    # ---------------------------------------------------------
    # 1. Get model
    # ---------------------------------------------------------

    start = time.perf_counter()

    model = get_reranker()

    print(
        f"[RERANKER TIMER] model step: "
        f"{time.perf_counter() - start:.3f}s",
        flush=True,
    )

    # ---------------------------------------------------------
    # 2. Build pairs
    # ---------------------------------------------------------

    start = time.perf_counter()

    pairs = [
        [question, hit["text"]]
        for hit in hits
    ]

    print(
        f"[RERANKER TIMER] pairs creation: "
        f"{time.perf_counter() - start:.3f}s",
        flush=True,
    )

    # ---------------------------------------------------------
    # 3. CrossEncoder prediction
    # ---------------------------------------------------------

    start = time.perf_counter()

    scores = model.predict(pairs)

    predict_time = time.perf_counter() - start

    print(
        f"[RERANKER TIMER] model.predict: "
        f"{predict_time:.3f}s",
        flush=True,
    )

    # ---------------------------------------------------------
    # 4. Build reranked results
    # ---------------------------------------------------------

    start = time.perf_counter()

    reranked = []

    for hit, score in zip(hits, scores):
        item = dict(hit)
        item["rerank_score"] = float(score)
        reranked.append(item)

    reranked.sort(
        key=lambda x: x["rerank_score"],
        reverse=True,
    )

    result = reranked[:top_k]

    print(
        f"[RERANKER TIMER] sorting/results: "
        f"{time.perf_counter() - start:.3f}s",
        flush=True,
    )

    # ---------------------------------------------------------
    # TOTAL
    # ---------------------------------------------------------

    total_time = time.perf_counter() - total_start

    print(
        f"[RERANKER TIMER] TOTAL: "
        f"{total_time:.3f}s",
        flush=True,
    )

    return result