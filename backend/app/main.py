from fastapi import FastAPI
from sqlalchemy import text
from fastapi.middleware.cors import CORSMiddleware

from app.db.session import engine


from app.routes import auth, clients, projects, ingest, search, dashboard, worklogs, deliveries, payments, users, project_members, action_items
from app.services.ai.embeddings import get_model
from app.services.ai.reranker import get_reranker
from app.services.job_queue import start_worker

get_model()
get_reranker()



app = FastAPI(title="Vestige AI")


@app.on_event("startup")
def _start_job_queue_worker():
    start_worker()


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

@app.get("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))

    return {
        "api": "ok",
        "sqlserver": "ok"
    }