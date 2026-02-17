"""SQLite interface for Dracarys persistent storage."""

import json
import logging
from datetime import datetime
from pathlib import Path

import aiosqlite

logger = logging.getLogger(__name__)

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


class MemoryStore:
    """Async SQLite storage for brand profile, posts, preferences, and conversations."""

    def __init__(self, db_path: str = "data/dracarys.db"):
        self.db_path = db_path
        self._db: aiosqlite.Connection | None = None

    async def initialize(self):
        """Create database and tables if they don't exist."""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self.db_path)
        self._db.row_factory = aiosqlite.Row

        schema_sql = SCHEMA_PATH.read_text()
        await self._db.executescript(schema_sql)
        await self._db.commit()
        logger.info("Database initialized at %s", self.db_path)

    async def close(self):
        if self._db:
            await self._db.close()

    # --- Brand ---

    async def get_brand(self) -> dict | None:
        """Get the brand profile."""
        cursor = await self._db.execute("SELECT * FROM brand WHERE id = 1")
        row = await cursor.fetchone()
        if row is None:
            return None
        result = dict(row)
        if result.get("voice_attributes"):
            result["voice_attributes"] = json.loads(result["voice_attributes"])
        return result

    async def save_brand(self, name: str, description: str, voice_attributes: dict | None = None):
        """Create or update the brand profile."""
        voice_json = json.dumps(voice_attributes) if voice_attributes else None
        existing = await self.get_brand()
        if existing:
            await self._db.execute(
                "UPDATE brand SET name=?, description=?, voice_attributes=?, updated_at=? WHERE id=1",
                (name, description, voice_json, datetime.utcnow().isoformat()),
            )
        else:
            await self._db.execute(
                "INSERT INTO brand (id, name, description, voice_attributes) VALUES (1, ?, ?, ?)",
                (name, description, voice_json),
            )
        await self._db.commit()

    # --- Platforms ---

    async def save_platform(self, platform: str, credentials: str):
        """Store encrypted platform credentials."""
        # Upsert: replace if platform already exists
        await self._db.execute(
            "DELETE FROM platforms WHERE platform = ?", (platform,)
        )
        await self._db.execute(
            "INSERT INTO platforms (platform, credentials) VALUES (?, ?)",
            (platform, credentials),
        )
        await self._db.commit()

    async def get_platform(self, platform: str) -> dict | None:
        cursor = await self._db.execute(
            "SELECT * FROM platforms WHERE platform = ? AND is_active = 1",
            (platform,),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def get_active_platforms(self) -> list[dict]:
        cursor = await self._db.execute(
            "SELECT * FROM platforms WHERE is_active = 1"
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]

    # --- Posts ---

    async def save_post(
        self,
        platform: str,
        content: str,
        media_path: str | None = None,
        status: str = "draft",
        scheduled_for: str | None = None,
    ) -> int:
        """Save a post and return its ID."""
        cursor = await self._db.execute(
            "INSERT INTO posts (platform, content, media_path, status, scheduled_for) VALUES (?, ?, ?, ?, ?)",
            (platform, content, media_path, status, scheduled_for),
        )
        await self._db.commit()
        return cursor.lastrowid

    async def update_post_status(self, post_id: int, status: str, engagement_data: dict | None = None):
        """Update a post's status and optionally its engagement data."""
        engagement_json = json.dumps(engagement_data) if engagement_data else None
        posted_at = datetime.utcnow().isoformat() if status == "posted" else None
        await self._db.execute(
            "UPDATE posts SET status=?, posted_at=COALESCE(?, posted_at), engagement_data=COALESCE(?, engagement_data) WHERE id=?",
            (status, posted_at, engagement_json, post_id),
        )
        await self._db.commit()

    async def get_recent_posts(self, limit: int = 20) -> list[dict]:
        cursor = await self._db.execute(
            "SELECT * FROM posts ORDER BY created_at DESC LIMIT ?", (limit,)
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]

    async def get_scheduled_posts(self) -> list[dict]:
        """Get posts with status 'scheduled' that haven't been posted yet."""
        cursor = await self._db.execute(
            "SELECT * FROM posts WHERE status = 'scheduled' AND scheduled_for IS NOT NULL "
            "ORDER BY scheduled_for ASC"
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]

    async def get_posts_since(self, since_iso: str) -> list[dict]:
        """Get posts created since a given ISO timestamp."""
        cursor = await self._db.execute(
            "SELECT * FROM posts WHERE created_at >= ? ORDER BY created_at DESC",
            (since_iso,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]

    async def get_unused_media(self, limit: int = 5) -> list[dict]:
        """Get media files that haven't been used in any posted content."""
        cursor = await self._db.execute(
            "SELECT m.* FROM media m "
            "LEFT JOIN posts p ON m.file_path = p.media_path AND p.status IN ('posted', 'scheduled') "
            "WHERE p.id IS NULL "
            "ORDER BY m.uploaded_at DESC LIMIT ?",
            (limit,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]

    # --- Preferences ---

    async def get_preference(self, key: str) -> str | None:
        cursor = await self._db.execute(
            "SELECT value FROM preferences WHERE key = ?", (key,)
        )
        row = await cursor.fetchone()
        return row["value"] if row else None

    async def set_preference(self, key: str, value: str):
        await self._db.execute(
            "INSERT OR REPLACE INTO preferences (key, value, updated_at) VALUES (?, ?, ?)",
            (key, value, datetime.utcnow().isoformat()),
        )
        await self._db.commit()

    # --- Media ---

    async def save_media(self, file_path: str, file_type: str, description: str | None = None, tags: list | None = None) -> int:
        tags_json = json.dumps(tags) if tags else None
        cursor = await self._db.execute(
            "INSERT INTO media (file_path, file_type, description, tags) VALUES (?, ?, ?, ?)",
            (file_path, file_type, description, tags_json),
        )
        await self._db.commit()
        return cursor.lastrowid

    # --- Conversations ---

    async def add_message(self, role: str, content: str):
        """Add a message to conversation history."""
        await self._db.execute(
            "INSERT INTO conversations (role, content) VALUES (?, ?)",
            (role, content),
        )
        await self._db.commit()

    async def get_conversation_history(self, limit: int = 20) -> list[dict]:
        """Get recent conversation messages."""
        cursor = await self._db.execute(
            "SELECT role, content, created_at FROM conversations ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        rows = await cursor.fetchall()
        # Return in chronological order
        return [dict(r) for r in reversed(list(rows))]

    async def trim_conversations(self, keep: int = 50):
        """Keep only the most recent N conversation messages."""
        await self._db.execute(
            "DELETE FROM conversations WHERE id NOT IN (SELECT id FROM conversations ORDER BY id DESC LIMIT ?)",
            (keep,),
        )
        await self._db.commit()
