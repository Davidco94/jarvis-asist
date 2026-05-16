"""Import all model modules so their classes register on `Base.metadata`.

Alembic's autogenerate + `target_metadata` rely on every Mapped class being
imported before reflection. Add new models here when they land.
"""

from __future__ import annotations

from jarvis.db.models.audit import AuditLog
from jarvis.db.models.messages import Message
from jarvis.db.models.oauth import OAuthCredential

__all__ = ["AuditLog", "Message", "OAuthCredential"]
