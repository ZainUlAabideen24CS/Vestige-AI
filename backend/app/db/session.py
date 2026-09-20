import time
from sqlalchemy import create_engine, event
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=300,
    connect_args={"timeout": 90},
)

# Azure SQL serverless can refuse or drop the first connection while it wakes
# from auto-pause. Retry only transient errors.
_TRANSIENT = ("40613", "40197", "40501", "10054", "10060", "258",
              "11001", "Login timeout", "not currently available")


@event.listens_for(engine, "do_connect")
def _connect_with_retry(dialect, conn_rec, cargs, cparams):
    for attempt in range(5):
        try:
            return dialect.loaded_dbapi.connect(*cargs, **cparams)
        except Exception as exc:
            if attempt == 4 or not any(k in str(exc) for k in _TRANSIENT):
                raise
            time.sleep(10)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)