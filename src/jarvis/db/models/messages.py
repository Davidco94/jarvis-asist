"""messages — conversation history per thread. See SPEC US-2.1, US-X.8.

Schema lands in Phase 1 so US-X.8 retention partitioning is in place from day
one; the Phase 2 memory layer (short-term cache + fact extraction) will
populate it.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from jarvis.db.base import Base


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    thread_id: Mapped[str] = mapped_column(Text, index=True)
    role: Mapped[str] = mapped_column(Text)  # user | assistant | system | tool
    content: Mapped[str] = mapped_column(Text)
    tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        index=True,  # used by Phase 4 archival Beat job per US-X.8
    )
