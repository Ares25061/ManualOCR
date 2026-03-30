from __future__ import annotations

import os
import secrets
import sys
from dataclasses import dataclass
from pathlib import Path


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()

        if value.startswith(("'", '"')) and value.endswith(("'", '"')) and len(value) >= 2:
            value = value[1:-1]

        os.environ.setdefault(key, value)


def env_bool(name: str, default: bool) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default

    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_text(name: str, default: str) -> str:
    value = os.environ.get(name)
    if value is None:
        return default

    value = value.strip()
    return value or default


def local_data_dir() -> Path:
    if os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "ManualOCR"

    return Path.home() / ".manualocr"


@dataclass(frozen=True)
class Settings:
    app_name: str
    secret_key: str
    app_debug: bool
    project_root: Path
    storage_dir: Path
    upload_dir: Path
    database_path: Path
    cache_dir: Path
    history_limit: int
    max_upload_bytes: int
    default_label: str
    engine_label: str
    model_name: str
    python_binary: str
    device: str
    max_new_tokens: int
    num_beams: int
    cpu_threads: int
    cpu_interop_threads: int
    timeout_seconds: int
    max_image_dimension: int
    supported_formats: tuple[str, ...]
    allowed_extensions: tuple[str, ...]
    enable_preprocess: bool

    @classmethod
    def load(cls, project_root: Path) -> "Settings":
        project_root = project_root.resolve()
        load_dotenv(project_root / ".env")

        storage_dir = Path(env_text("APP_STORAGE_DIR", str(project_root / "storage"))).resolve()
        upload_dir = Path(env_text("APP_UPLOAD_DIR", str(storage_dir / "uploads"))).resolve()
        database_path = Path(env_text("APP_DATABASE_PATH", str(storage_dir / "manualocr.sqlite3"))).resolve()
        cache_dir = Path(env_text("OCR_CACHE_DIR", str(local_data_dir() / "huggingface-cache"))).resolve()

        return cls(
            app_name=env_text("APP_NAME", "ManualOCR"),
            secret_key=env_text("SECRET_KEY", secrets.token_hex(24)),
            app_debug=env_bool("APP_DEBUG", False),
            project_root=project_root,
            storage_dir=storage_dir,
            upload_dir=upload_dir,
            database_path=database_path,
            cache_dir=cache_dir,
            history_limit=int(os.environ.get("HISTORY_LIMIT", "10")),
            max_upload_bytes=int(os.environ.get("MAX_UPLOAD_MB", "15")) * 1024 * 1024,
            default_label=env_text("OCR_DEFAULT_LABEL", "cyrillic"),
            engine_label=env_text("OCR_ENGINE_LABEL", "TrOCR"),
            model_name=env_text("OCR_MODEL_NAME", "cyrillic-trocr/trocr-handwritten-cyrillic"),
            python_binary=env_text("OCR_PYTHON_BINARY", sys.executable),
            device=env_text("OCR_DEVICE", "cpu"),
            max_new_tokens=int(os.environ.get("OCR_MAX_NEW_TOKENS", "48")),
            num_beams=int(os.environ.get("OCR_NUM_BEAMS", "1")),
            cpu_threads=int(os.environ.get("OCR_CPU_THREADS", "1")),
            cpu_interop_threads=int(os.environ.get("OCR_CPU_INTEROP_THREADS", "1")),
            timeout_seconds=int(os.environ.get("OCR_TIMEOUT_SECONDS", "90")),
            max_image_dimension=int(os.environ.get("OCR_MAX_IMAGE_DIMENSION", "1800")),
            supported_formats=("JPG", "PNG", "BMP", "TIFF", "WEBP"),
            allowed_extensions=(".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"),
            enable_preprocess=env_bool("OCR_ENABLE_PREPROCESS", True),
        )

    def ensure_directories(self) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
