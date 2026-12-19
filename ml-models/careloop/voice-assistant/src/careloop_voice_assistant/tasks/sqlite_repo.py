"""Lightweight local SQLite implementation of :class:`TaskRepository`."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from careloop_voice_assistant.contracts.models import (
    LanguageCode,
    RecurrenceRule,
    Reminder,
    ReminderStatus,
)
from careloop_voice_assistant.tasks.repository import TaskRepository


class SqliteTaskRepository(TaskRepository):
    """Zero-dependency SQLite repository for local demos, tests, and standalone deployments."""

    def __init__(self, db_path: str | Path = "./data/careloop_reminders.db") -> None:
        self._is_memory = str(db_path) == ":memory:"
        self._db_path = ":memory:" if self._is_memory else str(Path(db_path))
        self._memory_conn: sqlite3.Connection | None = None

        if not self._is_memory:
            Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        else:
            self._memory_conn = sqlite3.connect(":memory:")
            self._memory_conn.row_factory = sqlite3.Row

        self._init_schema()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        if self._is_memory:
            assert self._memory_conn is not None
            try:
                yield self._memory_conn
                self._memory_conn.commit()
            except Exception:
                self._memory_conn.rollback()
                raise
            return

        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    due_time TEXT NOT NULL,
                    recurrence TEXT NOT NULL,
                    status TEXT NOT NULL,
                    language TEXT NOT NULL,
                    notes TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    @staticmethod
    def _row_to_reminder(row: sqlite3.Row) -> Reminder:
        return Reminder(
            id=row["id"],
            title=row["title"],
            due_time=datetime.fromisoformat(row["due_time"]),
            recurrence=RecurrenceRule(row["recurrence"]),
            status=ReminderStatus(row["status"]),
            language=LanguageCode(row["language"]),
            notes=row["notes"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def create(self, reminder: Reminder) -> Reminder:
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO reminders (
                    id, title, due_time, recurrence, status, language,
                    notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    reminder.id,
                    reminder.title,
                    reminder.due_time.isoformat(),
                    reminder.recurrence.value,
                    reminder.status.value,
                    reminder.language.value,
                    reminder.notes,
                    reminder.created_at.isoformat(),
                    reminder.updated_at.isoformat(),
                ),
            )
        return reminder

    def get(self, reminder_id: str) -> Reminder | None:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM reminders WHERE id = ?",
                (reminder_id,),
            ).fetchone()
        return self._row_to_reminder(row) if row is not None else None

    def list(
        self,
        *,
        status: ReminderStatus | None = None,
        due_before: datetime | None = None,
        due_after: datetime | None = None,
    ) -> list[Reminder]:
        clauses: list[str] = []
        params: list[str] = []
        if status is not None:
            clauses.append("status = ?")
            params.append(status.value)
        if due_before is not None:
            clauses.append("due_time <= ?")
            params.append(due_before.isoformat())
        if due_after is not None:
            clauses.append("due_time >= ?")
            params.append(due_after.isoformat())

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"SELECT * FROM reminders {where_sql} ORDER BY due_time ASC"
        with self._connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_reminder(row) for row in rows]

    def update(self, reminder: Reminder) -> Reminder:
        with self._connection() as conn:
            cursor = conn.execute(
                """
                UPDATE reminders
                SET title = ?, due_time = ?, recurrence = ?, status = ?,
                    language = ?, notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    reminder.title,
                    reminder.due_time.isoformat(),
                    reminder.recurrence.value,
                    reminder.status.value,
                    reminder.language.value,
                    reminder.notes,
                    reminder.updated_at.isoformat(),
                    reminder.id,
                ),
            )
        if cursor.rowcount == 0:
            raise KeyError(f"Reminder not found: {reminder.id}")
        return reminder

    def delete(self, reminder_id: str) -> bool:
        with self._connection() as conn:
            cursor = conn.execute(
                "DELETE FROM reminders WHERE id = ?",
                (reminder_id,),
            )
        return cursor.rowcount > 0

    def close(self) -> None:
        """Close persistent in-memory connection if open."""
        if self._memory_conn is not None:
            self._memory_conn.close()
            self._memory_conn = None
