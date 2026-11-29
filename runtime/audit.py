"""Durable append-only audit writer for production workflows."""
from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import psycopg

_SCHEMA = Path(__file__).resolve().parents[1] / "database" / "schemas" / "001_audit.sql"


@dataclass(frozen=True)
class AuditEvent:
    event_type: str
    actor_subject: str
    company_id: str
    correlation_id: str
    decision: str | None = None
    metadata: dict[str, Any] | None = None
    event_id: str | None = None


class AuditStore:
    def __init__(self, dsn: str, connect: Callable[..., Any] = psycopg.connect) -> None:
        if not dsn.strip():
            raise ValueError("Audit database DSN is required")
        self._dsn = dsn
        self._connect = connect
        self._initialized = False

    @classmethod
    def from_environment(cls) -> "AuditStore":
        return cls(os.environ.get("EAW_DATABASE_URL", os.environ.get("DATABASE_URL", "")))

    def _ensure_schema(self, connection: Any) -> None:
        if self._initialized:
            return
        connection.execute(_SCHEMA.read_text(encoding="utf-8"))
        connection.commit()
        self._initialized = True

    def append(self, event: AuditEvent) -> str:
        if not event.event_type or not event.actor_subject or not event.company_id or not event.correlation_id:
            raise ValueError("Audit events require type, actor, company, and correlation ID")
        event_id = event.event_id or str(uuid.uuid4())
        created_at = datetime.now(timezone.utc)
        metadata = event.metadata or {}
        with self._connect(self._dsn) as connection:
            self._ensure_schema(connection)
            connection.execute(
                """
                INSERT INTO eaw_audit_events
                    (event_id, event_type, actor_subject, company_id, correlation_id, decision, metadata, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s)
                """,
                (
                    event_id,
                    event.event_type,
                    event.actor_subject,
                    event.company_id,
                    event.correlation_id,
                    event.decision,
                    json.dumps(metadata, ensure_ascii=False),
                    created_at,
                ),
            )
            connection.commit()
        return event_id

    def get_idempotent(
        self, key: str, actor_subject: str, company_id: str
    ) -> tuple[str, dict[str, Any]] | None:
        with self._connect(self._dsn) as connection:
            self._ensure_schema(connection)
            row = connection.execute(
                """
                SELECT request_hash, response
                FROM eaw_idempotency_keys
                WHERE idempotency_key = %s AND actor_subject = %s AND company_id = %s
                  AND expires_at > now()
                """,
                (key, actor_subject, company_id),
            ).fetchone()
        if row is None:
            return None
        return str(row[0]), dict(row[1])

    def put_idempotent(
        self,
        key: str,
        actor_subject: str,
        company_id: str,
        request_hash: str,
        response: dict[str, Any],
        ttl_seconds: int = 86400,
    ) -> None:
        if not key or len(key) > 200:
            raise ValueError("Idempotency-Key must be between 1 and 200 characters")
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)
        with self._connect(self._dsn) as connection:
            self._ensure_schema(connection)
            connection.execute(
                """
                INSERT INTO eaw_idempotency_keys
                    (idempotency_key, actor_subject, company_id, request_hash, response, expires_at)
                VALUES (%s, %s, %s, %s, %s::jsonb, %s)
                ON CONFLICT (idempotency_key, actor_subject, company_id) DO NOTHING
                """,
                (
                    key,
                    actor_subject,
                    company_id,
                    request_hash,
                    json.dumps(response, ensure_ascii=False),
                    expires_at,
                ),
            )
            connection.commit()
