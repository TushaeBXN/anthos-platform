"""Per-model SQLite conversation + memory store."""
import sqlite3
import json
import os
from datetime import datetime
from typing import List, Dict, Optional


class ModelMemory:
    def __init__(self, db_path: str):
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    messages TEXT NOT NULL DEFAULT '[]'
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT UNIQUE NOT NULL,
                    value TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS mood (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    mood TEXT NOT NULL,
                    ts TEXT NOT NULL
                )
            """)
            conn.commit()

    # --- Conversations ---

    def save_conversation(self, conv_id: str, messages: List[Dict],
                          title: Optional[str] = None):
        if title is None:
            first = next((m["content"] for m in messages if m["role"] == "user"), "New chat")
            title = first[:60] + ("…" if len(first) > 60 else "")
        now = datetime.utcnow().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO conversations (id, title, created_at, updated_at, messages)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    updated_at = excluded.updated_at,
                    messages   = excluded.messages,
                    title      = COALESCE(conversations.title, excluded.title)
            """, (conv_id, title, now, now, json.dumps(messages)))
            conn.commit()

    def get_conversations(self) -> List[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute("""
                SELECT id, title, updated_at,
                       json_array_length(messages) as msg_count
                FROM conversations
                ORDER BY updated_at DESC
                LIMIT 100
            """).fetchall()
        return [{"id": r[0], "title": r[1], "updated_at": r[2], "count": r[3]}
                for r in rows]

    def get_conversation(self, conv_id: str) -> List[Dict]:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT messages FROM conversations WHERE id = ?", (conv_id,)
            ).fetchone()
        return json.loads(row[0]) if row else []

    def delete_conversation(self, conv_id: str):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))
            conn.commit()

    # --- Memories ---

    def remember(self, key: str, value: str):
        now = datetime.utcnow().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO memories (key, value, created_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """, (key, value, now))
            conn.commit()

    def recall(self, key: str) -> Optional[str]:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT value FROM memories WHERE key = ?", (key,)
            ).fetchone()
        return row[0] if row else None

    # --- Mood (Amy only) ---

    def set_mood(self, mood: str):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("INSERT INTO mood (mood, ts) VALUES (?, ?)",
                         (mood, datetime.utcnow().isoformat()))
            conn.commit()

    def get_mood(self) -> str:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT mood FROM mood ORDER BY ts DESC LIMIT 1"
            ).fetchone()
        return row[0] if row else "curious"
