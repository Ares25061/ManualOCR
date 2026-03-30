from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import platform
from pathlib import Path

from .config import Settings
from .ocr import TrOCRRecognizer


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ManualOCR TrOCR worker")
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--image")
    parser.add_argument("--language", default="cyrillic")
    parser.add_argument("--status", action="store_true")
    return parser.parse_args()


def build_settings(project_root: str) -> Settings:
    return Settings.load(Path(project_root).resolve())


def collect_status(settings: Settings) -> dict[str, object]:
    missing = [
        module_name
        for module_name in ("torch", "transformers", "PIL")
        if importlib.util.find_spec(module_name) is None
    ]

    if missing:
        return {
            "ok": False,
            "engine": settings.engine_label,
            "binary": settings.python_binary,
            "message": f"Не найдены Python-пакеты: {', '.join(missing)}.",
        }

    return {
        "ok": True,
        "engine": settings.engine_label,
        "binary": settings.python_binary,
        "message": (
            f"Python {platform.python_version()} готов. "
            f"Модель: {settings.model_name}. "
            f"Таймаут: {settings.timeout_seconds} сек. "
            f"CPU-потоки: {settings.cpu_threads}."
        ),
    }


def main() -> int:
    args = parse_args()
    settings = build_settings(args.project_root)

    if args.status:
        print(json.dumps(collect_status(settings), ensure_ascii=False))
        return 0

    if not args.image:
        print(
            json.dumps(
                {"ok": False, "message": "Не передан путь к изображению."},
                ensure_ascii=False,
            )
        )
        return 1

    recognizer = TrOCRRecognizer(settings, isolated=False)

    try:
        with contextlib.redirect_stdout(io.StringIO()):
            result = recognizer.recognize(Path(args.image).resolve(), args.language)
    except Exception as exception:  # noqa: BLE001
        print(json.dumps({"ok": False, "message": str(exception)}, ensure_ascii=False))
        return 1

    print(
        json.dumps(
            {
                "ok": True,
                "text": result.text,
                "engine": result.engine,
                "details": result.details or "",
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
