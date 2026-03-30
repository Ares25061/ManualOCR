from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from flask import Flask, flash, redirect, render_template, request, send_from_directory, url_for
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from .config import Settings
from .database import DocumentRepository
from .models import DocumentRecord
from .ocr import TrOCRRecognizer


def create_app(settings: Settings | None = None) -> Flask:
    project_root = Path(__file__).resolve().parent.parent
    settings = settings or Settings.load(project_root)

    settings.ensure_directories()

    app = Flask(__name__, template_folder=str(project_root / "templates"))
    app.config["MAX_CONTENT_LENGTH"] = settings.max_upload_bytes
    app.config["SECRET_KEY"] = settings.secret_key

    repository = DocumentRepository(settings.database_path)
    repository.initialize()

    recognizer = TrOCRRecognizer(settings)

    app.extensions["settings"] = settings
    app.extensions["repository"] = repository
    app.extensions["recognizer"] = recognizer

    @app.errorhandler(RequestEntityTooLarge)
    def file_too_large(_error: RequestEntityTooLarge):
        flash("Размер скана не должен превышать 15 МБ.", "error")
        return redirect(url_for("dashboard"))

    @app.get("/")
    def dashboard():
        documents = repository.list_recent(settings.history_limit)
        selected_document = resolve_selected_document(
            repository=repository,
            documents=documents,
            requested_id=request.args.get("document", type=int),
        )

        return render_template(
            "index.html",
            app_name=settings.app_name,
            default_label=settings.default_label,
            documents=documents,
            engine_status=recognizer.status(),
            model_name=settings.model_name,
            selected_document=selected_document,
            supported_formats=settings.supported_formats,
        )

    @app.post("/documents")
    def create_document():
        uploaded = request.files.get("scan")
        label = (request.form.get("language") or settings.default_label).strip() or settings.default_label

        if uploaded is None or uploaded.filename is None or uploaded.filename.strip() == "":
            flash("Загрузите скан или фотографию рукописного текста.", "error")
            return redirect(url_for("dashboard"))

        original_name = uploaded.filename.strip()
        safe_name = secure_filename(original_name) or "scan"
        extension = Path(original_name).suffix.lower() or Path(safe_name).suffix.lower()

        if extension not in settings.allowed_extensions:
            flash("Поддерживаются только JPG, PNG, BMP, TIFF и WEBP.", "error")
            return redirect(url_for("dashboard"))

        stored_name = f"{uuid4().hex}{extension}"
        stored_path = settings.upload_dir / stored_name
        uploaded.save(stored_path)

        document_id = repository.create(
            original_name=original_name,
            stored_name=stored_name,
            mime_type=uploaded.mimetype or "application/octet-stream",
            size_bytes=stored_path.stat().st_size if stored_path.exists() else 0,
            language=label,
            status="processing",
            ocr_engine=settings.engine_label,
        )

        try:
            result = recognizer.recognize(stored_path, label)
            repository.mark_completed(
                document_id=document_id,
                extracted_text=result.text,
                ocr_engine=result.engine,
            )

            flash(
                "Скан успешно обработан локальным TrOCR."
                if result.text.strip()
                else "OCR завершён, но читаемый текст не найден.",
                "success",
            )
        except Exception as exception:  # noqa: BLE001
            repository.mark_failed(document_id=document_id, error_message=str(exception))
            flash(str(exception), "error")

        return redirect(url_for("dashboard", document=document_id))

    @app.get("/documents/<int:document_id>/file")
    def document_file(document_id: int):
        document = repository.get(document_id)

        if document is None:
            return ("Не найдено", 404)

        return send_from_directory(settings.upload_dir, document.stored_name, mimetype=document.mime_type)

    return app


def resolve_selected_document(
    repository: DocumentRepository,
    documents: list[DocumentRecord],
    requested_id: int | None,
) -> DocumentRecord | None:
    if requested_id is not None:
        selected = repository.get(requested_id)
        if selected is not None:
            if all(document.id != selected.id for document in documents):
                documents.insert(0, selected)
            return selected

    return documents[0] if documents else None
