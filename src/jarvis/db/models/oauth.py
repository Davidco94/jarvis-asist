"""oauth_credentials — encrypted OAuth tokens. See SPEC US-1.3.

Tokens are encrypted with Fernet symmetric encryption (key from env) before
landing here; the column type is `bytea`. Refresh-token rotation is persisted
on every refresh per US-1.3.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, LargeBinary, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from jarvis.db.base import Base


class OAuthCredential(Base):
    __tablename__ = "oauth_credentials"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(
        Text, unique=True
    )  # 'google' (one row per provider for now)
    scopes: Mapped[str] = mapped_column(Text)  # space-separated, matches Google convention
    encrypted_refresh_token: Mapped[bytes] = mapped_column(LargeBinary)
    encrypted_access_token: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    access_token_expires_at: Mapped[datetime | None] = mapped_column(nullable=True)
    last_refreshed_at: Mapped[datetime] = mapped_column(server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
