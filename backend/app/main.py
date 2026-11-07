
import asyncio
import os
import requests

from dotenv import load_dotenv
from fastapi import FastAPI
from sqlalchemy import text
from fastapi.middleware.cors import CORSMiddleware

from app.db.session import engine

from app.routes import (
    auth,
    clients,
    projects,
    ingest,
    search,
    dashboard,
    worklogs,
    deliveries,
    payments,
    users,
    project_members,
    action_items
)

from app.services.ai.embeddings import get_model
from app.services.ai.reranker import get_reranker
from app.services.job_queue import start_worker

# Load environment variables
load_dotenv()

# Initialize AI models
get_model()
get_reranker()

app = FastAPI(title="Vestige AI")


# Qdrant Keep Alive
async def qdrant_keep_alive():
    while True:
        try:
            url = os.getenv("QDRANT_URL")
            api_key = os.getenv("QDRANT_API_KEY")

            if not url or not api_key:
                print("Qdrant credentials missing!")

            else:
                response = await asyncio.to_thread(
                    requests.get,
                    f"{url.rstrip('/')}/collections",
                    headers={"api-key": api_key},
                    timeout=15
                )

                print(
                    "Qdrant Keep Alive:",
                    response.status_code
                )

                response.raise_for_status()

        except Exception as e:
            print("Qdrant Keep Alive Error:", e)

        # Wait 24 hours before next request
        await asyncio.sleep(24 * 60 * 60)


# Startup Event
@app.on_event("startup")
async def startup_event():
    start_worker()

    app.state.qdrant_task = asyncio.create_task(
        qdrant_keep_alive()
    )


# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "https://vestige-ai-chi.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Routers
app.include_router(auth.router)
app.include_router(clients.router)
app.include_router(projects.router)
app.include_router(ingest.router)
app.include_router(search.router)
app.include_router(dashboard.router)
app.include_router(worklogs.router)
app.include_router(deliveries.router)
app.include_router(payments.router)
app.include_router(users.router)
app.include_router(project_members.router)
app.include_router(action_items.router)


# Health Check
@app.get("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))

    return {
        "api": "ok",
        "sqlserver": "ok"
    }
