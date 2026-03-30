from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from .models import DocumentRecord


class DocumentRepository:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS ocr_documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    original_name TEXT NOT NULL,
                    stored_name TEXT NOT NULL,
                    mime_type TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL DEFAULT 0,
                    language TEXT NOT NULL DEFAULT 'cyrillic',
                    status TEXT NOT NULL DEFAULT 'processing',
                    ocr_engine TEXT,
                    extracted_text TEXT,
                    error_message TEXT,
                    created_at TEXT NOT NULL,
                    processed_at TEXT
                )
                """
            )

    def list_recent(self, limit: int) -> list[DocumentRecord]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM ocr_documents
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [self.to_record(row) for row in rows]

    def get(self, document_id: int) -> DocumentRecord | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM ocr_documents
                WHERE id = ?
                """,
                (document_id,),
            ).fetchone()

        return self.to_record(row) if row is not None else None

    def create(
        self,
        *,
        original_name: str,
        stored_name: str,
        mime_type: str,
        size_bytes: int,
        language: str,
        status: str,
        ocr_engine: str,
    ) -> int:
        timestamp = self.timestamp()

        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO ocr_documents (
                    original_name,
                    stored_name,
                    mime_type,
                    size_bytes,
                    language,
                    status,
                    ocr_engine,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    original_name,
                    stored_name,
                    mime_type,
                    size_bytes,
                    language,
                    status,
                    ocr_engine,
                    timestamp,
                ),
            )

        return int(cursor.lastrowid)

    def mark_completed(self, *, document_id: int, extracted_text: str, ocr_engine: str) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                UPDATE ocr_documents
                SET status = 'completed',
                    ocr_engine = ?,
                    extracted_text = ?,
                    error_message = NULL,
                    processed_at = ?
                WHERE id = ?
                """,
                (
                    ocr_engine,
                    extracted_text,
                    self.timestamp(),
                    document_id,
                ),
            )

    def mark_failed(self, *, document_id: int, error_message: str) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                UPDATE ocr_documents
                SET status = 'failed',
                    error_message = ?,
                    processed_at = ?
                WHERE id = ?
                """,
                (
                    error_message,
                    self.timestamp(),
                    document_id,
                ),
            )

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def timestamp() -> str:
        return datetime.now().isoformat(timespec="seconds")

    @staticmethod
    def to_record(row: sqlite3.Row) -> DocumentRecord:
        return DocumentRecord(
            id=int(row["id"]),
            original_name=str(row["original_name"]),
            stored_name=str(row["stored_name"]),
            mime_type=str(row["mime_type"]),
            size_bytes=int(row["size_bytes"]),
            language=str(row["language"]),
            status=str(row["status"]),
            ocr_engine=str(row["ocr_engine"]) if row["ocr_engine"] is not None else None,
            extracted_text=str(row["extracted_text"]) if row["extracted_text"] is not None else None,
            error_message=str(row["error_message"]) if row["error_message"] is not None else None,
            created_at=datetime.fromisoformat(str(row["created_at"])),
            processed_at=datetime.fromisoformat(str(row["processed_at"])) if row["processed_at"] else None,
        )
