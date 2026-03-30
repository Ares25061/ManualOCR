from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class EngineStatus:
    available: bool
    engine: str
    binary: str
    message: str


@dataclass(slots=True)
class RecognitionResult:
    text: str
    engine: str
    details: str | None = None


@dataclass(slots=True)
class DocumentRecord:
    id: int
    original_name: str
    stored_name: str
    mime_type: str
    size_bytes: int
    language: str
    status: str
    ocr_engine: str | None
    extracted_text: str | None
    error_message: str | None
    created_at: datetime
    processed_at: datetime | None

    @property
    def status_class(self) -> str:
        return {
            "completed": "ok",
            "failed": "bad",
        }.get(self.status, "proc")

    @property
    def status_label(self) -> str:
        return {
            "completed": "Готово",
            "failed": "Ошибка OCR",
        }.get(self.status, "В обработке")

    @property
    def history_status_label(self) -> str:
        return {
            "completed": "Готово",
            "failed": "Ошибка",
        }.get(self.status, "Процесс")

    @property
    def preview_text(self) -> str:
        if self.extracted_text and self.extracted_text.strip():
            compact = " ".join(self.extracted_text.split())
            return compact[:117] + "..." if len(compact) > 120 else compact

        if self.error_message and self.error_message.strip():
            return self.error_message

        return "Текст ещё не извлечён."
