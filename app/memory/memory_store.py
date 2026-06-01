"""Redis + Postgres-backed conversation memory store."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import psycopg
import redis
from psycopg.rows import dict_row

from app.config.settings import get_logger, settings

logger = get_logger(__name__)


@dataclass
class ConversationContext:
    """Memory context used to enrich a query request."""

    conversation_id: str
    memory_summary: str
    recent_messages: List[Dict[str, Any]]


class ConversationMemoryStore:
    """Manages short-term session memory in Redis and durable history in Postgres."""

    def __init__(self) -> None:
        self.enabled = settings.ENABLE_MEMORY
        self.redis_client: Optional[redis.Redis] = None
        self._db_ready = False

        if not self.enabled:
            return

        self._init_redis()
        self._init_postgres()

    def _init_redis(self) -> None:
        try:
            self.redis_client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
            self.redis_client.ping()
        except Exception as exc:
            logger.warning("memory_redis_unavailable", error=str(exc))
            self.redis_client = None

    def _init_postgres(self) -> None:
        try:
            with psycopg.connect(settings.POSTGRES_DSN, autocommit=True) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
            self._db_ready = True
        except Exception as exc:
            logger.warning("memory_postgres_unavailable", error=str(exc))
            self._db_ready = False

    def is_healthy(self) -> bool:
        """Return whether memory backends are available."""
        if not self.enabled:
            return False
        redis_ok = self.redis_client is not None
        return self._db_ready and redis_ok

    def initialize_schema(self) -> None:
        """Create memory tables if they do not exist."""
        if not self.enabled or not self._db_ready:
            return

        try:
            with psycopg.connect(settings.POSTGRES_DSN, autocommit=True) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS conversations (
                            conversation_id TEXT PRIMARY KEY,
                            user_id TEXT NOT NULL,
                            summary TEXT NOT NULL DEFAULT '',
                            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                            last_activity_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                        );
                        """
                    )
                    cur.execute(
                        """
                        CREATE TABLE IF NOT EXISTS conversation_messages (
                            id BIGSERIAL PRIMARY KEY,
                            conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,
                            user_id TEXT NOT NULL,
                            role TEXT NOT NULL,
                            content TEXT NOT NULL,
                            metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
                            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                        );
                        """
                    )
                    cur.execute(
                        """
                        CREATE INDEX IF NOT EXISTS idx_conversation_messages_lookup
                        ON conversation_messages (conversation_id, created_at DESC);
                        """
                    )
                    logger.info("conversation_schema_initialized")
        except Exception as e:
            # Log but don't fail startup if schema already exists
            logger.warning("schema_initialization_error", error=str(e))

    def _history_key(self, user_id: str, conversation_id: str) -> str:
        return f"memory:session:{user_id}:{conversation_id}:messages"

    def _summary_key(self, user_id: str, conversation_id: str) -> str:
        return f"memory:session:{user_id}:{conversation_id}:summary"

    def get_or_create_conversation(self, user_id: str, conversation_id: Optional[str] = None) -> str:
        """Resolve a conversation ID and ensure a row exists."""
        if not self.enabled or not self._db_ready:
            return conversation_id or str(uuid.uuid4())

        conv_id = conversation_id or str(uuid.uuid4())
        with psycopg.connect(settings.POSTGRES_DSN, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO conversations (conversation_id, user_id)
                    VALUES (%s, %s)
                    ON CONFLICT (conversation_id)
                    DO UPDATE SET last_activity_at = NOW();
                    """,
                    (conv_id, user_id),
                )
        return conv_id

    def get_context(self, user_id: str, conversation_id: str) -> ConversationContext:
        """Get recent conversation context from cache/db."""
        if not self.enabled:
            return ConversationContext(conversation_id, "", [])

        recent_messages = self._get_recent_messages(user_id, conversation_id)
        memory_summary = self._get_summary(user_id, conversation_id)
        return ConversationContext(
            conversation_id=conversation_id,
            memory_summary=memory_summary,
            recent_messages=recent_messages,
        )

    def _get_recent_messages(self, user_id: str, conversation_id: str) -> List[Dict[str, Any]]:
        key = self._history_key(user_id, conversation_id)
        if self.redis_client is not None:
            cached = self.redis_client.lrange(key, 0, settings.SESSION_HISTORY_LIMIT - 1)
            if cached:
                return [json.loads(item) for item in cached]

        if not self._db_ready:
            return []

        with psycopg.connect(settings.POSTGRES_DSN, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT role, content, metadata, created_at
                    FROM conversation_messages
                    WHERE conversation_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s;
                    """,
                    (conversation_id, settings.SESSION_HISTORY_LIMIT),
                )
                rows = cur.fetchall()

        messages = [
            {
                "role": row["role"],
                "content": row["content"],
                "metadata": row.get("metadata") or {},
                "created_at": row["created_at"].isoformat() if row.get("created_at") else None,
            }
            for row in reversed(rows)
        ]

        if self.redis_client is not None and messages:
            pipe = self.redis_client.pipeline()
            for message in reversed(messages):
                pipe.lpush(key, json.dumps(message))
            pipe.ltrim(key, 0, settings.SESSION_HISTORY_LIMIT - 1)
            pipe.expire(key, settings.SESSION_TTL_SECONDS)
            pipe.execute()

        return messages

    def _get_summary(self, user_id: str, conversation_id: str) -> str:
        key = self._summary_key(user_id, conversation_id)
        if self.redis_client is not None:
            cached = self.redis_client.get(key)
            if cached:
                return cached

        if not self._db_ready:
            return ""

        with psycopg.connect(settings.POSTGRES_DSN, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT summary FROM conversations WHERE conversation_id = %s;",
                    (conversation_id,),
                )
                row = cur.fetchone()

        summary = row["summary"] if row else ""
        if self.redis_client is not None and summary:
            self.redis_client.setex(key, settings.SESSION_TTL_SECONDS, summary)
        return summary

    def append_message(
        self,
        user_id: str,
        conversation_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Persist one message turn and update session cache."""
        payload = {
            "role": role,
            "content": content,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        if self._db_ready:
            with psycopg.connect(settings.POSTGRES_DSN, autocommit=True) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO conversation_messages
                        (conversation_id, user_id, role, content, metadata)
                        VALUES (%s, %s, %s, %s, %s::jsonb);
                        """,
                        (conversation_id, user_id, role, content, json.dumps(metadata or {})),
                    )
                    cur.execute(
                        """
                        UPDATE conversations
                        SET last_activity_at = NOW()
                        WHERE conversation_id = %s;
                        """,
                        (conversation_id,),
                    )

        if self.redis_client is not None:
            key = self._history_key(user_id, conversation_id)
            pipe = self.redis_client.pipeline()
            pipe.lpush(key, json.dumps(payload))
            pipe.ltrim(key, 0, settings.SESSION_HISTORY_LIMIT - 1)
            pipe.expire(key, settings.SESSION_TTL_SECONDS)
            pipe.execute()

    def refresh_summary(self, user_id: str, conversation_id: str) -> str:
        """Generate and persist a rolling deterministic summary."""
        if not self._db_ready:
            return ""

        with psycopg.connect(settings.POSTGRES_DSN, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT role, content
                    FROM conversation_messages
                    WHERE conversation_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s;
                    """,
                    (conversation_id, settings.SUMMARY_WINDOW_MESSAGES),
                )
                rows = list(reversed(cur.fetchall()))

        if not rows:
            summary = ""
        else:
            lines = []
            for row in rows:
                prefix = "User" if row["role"] == "user" else "Assistant"
                snippet = row["content"].strip().replace("\n", " ")
                lines.append(f"{prefix}: {snippet[:180]}")
            summary = "Recent conversation context:\n- " + "\n- ".join(lines[-6:])

        with psycopg.connect(settings.POSTGRES_DSN, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE conversations
                    SET summary = %s, last_activity_at = NOW()
                    WHERE conversation_id = %s;
                    """,
                    (summary, conversation_id),
                )

        if self.redis_client is not None:
            self.redis_client.setex(
                self._summary_key(user_id, conversation_id),
                settings.SESSION_TTL_SECONDS,
                summary,
            )

        return summary

    def get_history(self, conversation_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Fetch persisted history from Postgres."""
        if not self._db_ready:
            return []

        with psycopg.connect(settings.POSTGRES_DSN, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT role, content, metadata, created_at
                    FROM conversation_messages
                    WHERE conversation_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s;
                    """,
                    (conversation_id, limit),
                )
                rows = list(reversed(cur.fetchall()))

        return [
            {
                "role": row["role"],
                "content": row["content"],
                "metadata": row.get("metadata") or {},
                "created_at": row["created_at"].isoformat() if row.get("created_at") else None,
            }
            for row in rows
        ]


memory_store = ConversationMemoryStore()
