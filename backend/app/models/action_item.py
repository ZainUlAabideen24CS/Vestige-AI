from datetime import datetime
from sqlalchemy import String, Unicode, UnicodeText, DateTime, Boolean, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class ActionItem(Base):
    __tablename__ = "action_items"

    id: Mapped[int] = mapped_column(primary_key=True)

    description: Mapped[str] = mapped_column(UnicodeText)

    status: Mapped[str] = mapped_column(String(20), default="pending")
    # pending | in_progress | done

    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id"), nullable=True
    )

    meeting_id: Mapped[int | None] = mapped_column(
        ForeignKey("meetings.id"), nullable=True
    )

    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("documents.id"), nullable=True
    )

    assigned_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    # The raw name Gemini extracted, kept even if we
    # couldn't match it to a real user account.
    assigned_name_raw: Mapped[str | None] = mapped_column(
        Unicode(150), nullable=True
    )

    # "high" | "low" | "confirmed" (set after manual confirmation)
    confidence: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )

    # True when AI could not confidently assign this task;
    # a Project Manager / Admin must pick the right employee.
    needs_confirmation: Mapped[bool] = mapped_column(
        Boolean, default=False
    )

    # Who confirmed/reassigned this task (if manually confirmed).
    assigned_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    deadline: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )