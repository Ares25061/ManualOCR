from __future__ import annotations

import json
import math
import os
import re
import subprocess
import unicodedata
import warnings
from pathlib import Path
from threading import Lock

from .config import Settings
from .models import EngineStatus, RecognitionResult


warnings.filterwarnings("ignore", message=r".*max_new_tokens.*max_length.*")
warnings.filterwarnings("ignore", message=r".*unauthenticated requests to the HF Hub.*")


class TrOCRRecognizer:
    def __init__(self, settings: Settings, isolated: bool = True) -> None:
        self.settings = settings
        self.isolated = isolated
        self._lock = Lock()
        self._processor = None
        self._model = None
        self._torch = None
        self._device = None

    def status(self) -> EngineStatus:
        try:
            payload = self._run_worker("--status")
        except Exception as exception:  # noqa: BLE001
            return EngineStatus(
                available=False,
                engine=self.settings.engine_label,
                binary=self.settings.python_binary,
                message=str(exception),
            )

        return EngineStatus(
            available=bool(payload.get("ok")),
            engine=str(payload.get("engine", self.settings.engine_label)),
            binary=str(payload.get("binary", self.settings.python_binary)),
            message=str(payload.get("message", "Статус OCR не получен.")),
        )

    def recognize(self, image_path: Path, language_label: str) -> RecognitionResult:
        if self.isolated:
            return self._recognize_in_subprocess(image_path, language_label)

        self._ensure_model_loaded()

        from PIL import Image

        image = Image.open(image_path)

        try:
            variants = self.prepare_image_variants(image)
        finally:
            image.close()

        attempts: list[dict[str, float | str]] = []

        with self._torch.inference_mode():
            for label, variant in variants:
                pixel_values = self._processor(images=variant, return_tensors="pt").pixel_values.to(self._device)
                generated = self._model.generate(
                    pixel_values,
                    max_new_tokens=self.settings.max_new_tokens,
                    num_beams=self.settings.num_beams,
                    early_stopping=True,
                    return_dict_in_generate=True,
                    output_scores=True,
                )
                text = self.normalize_text(
                    self._processor.batch_decode(generated.sequences, skip_special_tokens=True)[0]
                )

                if not text:
                    continue

                confidence = self.sequence_confidence(generated)
                attempts.append(
                    {
                        "label": label,
                        "text": text,
                        "confidence": confidence,
                        "score": self.text_score(text, confidence, label),
                    }
                )

        if not attempts:
            raise RuntimeError("Модель не смогла извлечь читаемый текст из изображения.")

        attempts.sort(key=lambda item: float(item["score"]), reverse=True)
        best = attempts[0]
        details = "\n".join(
            (
                f"[variant={item['label']}][confidence={float(item['confidence']):.2f}]"
                f"[score={float(item['score']):.2f}] {item['text']}"
            )
            for item in attempts[:6]
        )

        return RecognitionResult(
            text=str(best["text"]),
            engine=f"{self.settings.engine_label} ({self.settings.model_name})",
            details=details,
        )

    def _recognize_in_subprocess(self, image_path: Path, language_label: str) -> RecognitionResult:
        payload = self._run_worker(
            "--image",
            str(image_path),
            "--language",
            language_label or self.settings.default_label,
        )

        if not payload.get("ok"):
            raise RuntimeError(str(payload.get("message", "OCR завершился с ошибкой.")))

        return RecognitionResult(
            text=str(payload.get("text", "")),
            engine=str(payload.get("engine", self.settings.engine_label)),
            details=str(payload.get("details", "")) or None,
        )

    def _run_worker(self, *args: str) -> dict[str, object]:
        command = [
            self.settings.python_binary,
            "-X",
            "utf8",
            "-m",
            "manualocr.ocr_worker",
            "--project-root",
            str(self.settings.project_root),
            *args,
        ]

        try:
            completed = subprocess.run(
                command,
                cwd=str(self.settings.project_root),
                env=self._worker_env(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.settings.timeout_seconds,
                check=False,
                creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0),
            )
        except FileNotFoundError as exception:
            raise RuntimeError(f"Python для OCR не найден: {self.settings.python_binary}") from exception
        except subprocess.TimeoutExpired as exception:
            raise RuntimeError(
                "OCR остановлен по таймауту. "
                f"Обработка превысила {self.settings.timeout_seconds} сек. "
                "Попробуйте обрезать скан до одного слова или уменьшить изображение."
            ) from exception

        stdout = (completed.stdout or "").strip()
        stderr = (completed.stderr or "").strip()

        try:
            payload = json.loads(stdout) if stdout else {}
        except json.JSONDecodeError as exception:
            message = stderr or stdout or "OCR вернул некорректный ответ."
            raise RuntimeError(message) from exception

        if completed.returncode != 0 and not payload.get("message"):
            payload["message"] = stderr or stdout or "OCR завершился с ошибкой."

        return payload

    def _worker_env(self) -> dict[str, str]:
        environment = os.environ.copy()
        project_path = str(self.settings.project_root)
        pythonpath = environment.get("PYTHONPATH", "")

        environment.update(
            {
                "PYTHONUTF8": "1",
                "HF_HOME": str(self.settings.cache_dir),
                "TRANSFORMERS_CACHE": str(self.settings.cache_dir),
                "HF_HUB_DISABLE_PROGRESS_BARS": "1",
                "TOKENIZERS_PARALLELISM": "false",
                "OMP_NUM_THREADS": str(self.settings.cpu_threads),
                "OPENBLAS_NUM_THREADS": str(self.settings.cpu_threads),
                "MKL_NUM_THREADS": str(self.settings.cpu_threads),
                "NUMEXPR_NUM_THREADS": str(self.settings.cpu_threads),
                "OMP_WAIT_POLICY": "PASSIVE",
                "KMP_BLOCKTIME": "0",
                "PYTHONPATH": project_path if not pythonpath else f"{project_path}{os.pathsep}{pythonpath}",
            }
        )

        return environment

    def _ensure_model_loaded(self) -> None:
        if self._processor is not None and self._model is not None and self._torch is not None:
            return

        with self._lock:
            if self._processor is not None and self._model is not None and self._torch is not None:
                return

            self._import_dependencies()

            if self.settings.device == "auto":
                self._device = "cuda" if self._torch.cuda.is_available() else "cpu"
            else:
                self._device = self.settings.device

            self._processor = self._processor_class.from_pretrained(
                self.settings.model_name,
                cache_dir=self.settings.cache_dir,
            )
            self._model = self._model_class.from_pretrained(
                self.settings.model_name,
                cache_dir=self.settings.cache_dir,
            )
            self._model.to(self._device)
            self._model.eval()

    def _import_dependencies(self) -> None:
        if self._torch is not None:
            return

        os.environ.setdefault("HF_HOME", str(self.settings.cache_dir))
        os.environ.setdefault("TRANSFORMERS_CACHE", str(self.settings.cache_dir))
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        os.environ.setdefault("OMP_NUM_THREADS", str(self.settings.cpu_threads))
        os.environ.setdefault("OPENBLAS_NUM_THREADS", str(self.settings.cpu_threads))
        os.environ.setdefault("MKL_NUM_THREADS", str(self.settings.cpu_threads))
        os.environ.setdefault("NUMEXPR_NUM_THREADS", str(self.settings.cpu_threads))
        os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")
        os.environ.setdefault("KMP_BLOCKTIME", "0")

        from transformers import TrOCRProcessor, VisionEncoderDecoderModel, logging as transformers_logging
        import torch

        transformers_logging.set_verbosity_error()
        torch.set_num_threads(max(1, self.settings.cpu_threads))
        if hasattr(torch, "set_num_interop_threads"):
            try:
                torch.set_num_interop_threads(max(1, self.settings.cpu_interop_threads))
            except RuntimeError:
                pass

        self._torch = torch
        self._processor_class = TrOCRProcessor
        self._model_class = VisionEncoderDecoderModel

    @staticmethod
    def normalize_text(text: str) -> str:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{2,}", "\n", text)
        return text.strip()

    def prepare_image_variants(self, image):
        from PIL import Image, ImageOps

        def flatten(source):
            if source.mode in ("RGBA", "LA"):
                background = Image.new("RGBA", source.size, (255, 255, 255, 255))
                return Image.alpha_composite(background, source.convert("RGBA")).convert("RGB")
            return source.convert("RGB")

        def shrink_large(source):
            width, height = source.size
            max_dimension = max(width, height)

            if max_dimension <= self.settings.max_image_dimension:
                return source

            scale = self.settings.max_image_dimension / max(max_dimension, 1)
            return source.resize(
                (max(1, int(round(width * scale))), max(1, int(round(height * scale)))),
                resample=Image.Resampling.LANCZOS,
            )

        def crop_to_content(source):
            grayscale = ImageOps.grayscale(source)
            binary = grayscale.point(lambda value: 0 if value < 220 else 255)
            bbox = ImageOps.invert(binary).getbbox()

            if bbox is None:
                return source

            left, top, right, bottom = bbox
            padding = max(18, int(min(source.size) * 0.06))

            return source.crop(
                (
                    max(0, left - padding),
                    max(0, top - padding),
                    min(source.width, right + padding),
                    min(source.height, bottom + padding),
                )
            )

        def ensure_size(source):
            width, height = source.size
            max_dimension = max(width, height)

            if max_dimension >= 1400:
                return source

            scale = min(3.0, max(1.0, 1400 / max(max_dimension, 1)))

            if scale <= 1.05:
                return source

            return source.resize(
                (max(1, int(round(width * scale))), max(1, int(round(height * scale)))),
                resample=Image.Resampling.LANCZOS,
            )

        def pad(source):
            padding = max(20, int(min(source.size) * 0.08))
            canvas = Image.new("RGB", (source.width + padding * 2, source.height + padding * 2), "white")
            canvas.paste(source, (padding, padding))
            return canvas

        base = shrink_large(flatten(image))

        if not self.settings.enable_preprocess:
            return [("original", pad(ensure_size(base)))]

        cropped = pad(ensure_size(crop_to_content(base)))
        grayscale = ImageOps.autocontrast(ImageOps.grayscale(cropped), cutoff=1).convert("RGB")

        return [
            ("cropped", cropped),
            ("grayscale", grayscale),
        ]

    def sequence_confidence(self, generated) -> float:
        scores = getattr(generated, "scores", None)
        sequences = getattr(generated, "sequences", None)

        if not scores or sequences is None:
            return 0.0

        try:
            transition_scores = self._model.compute_transition_scores(
                sequences,
                scores,
                getattr(generated, "beam_indices", None),
                normalize_logits=True,
            )
            values = [float(value) for value in transition_scores[0].tolist() if value != 0.0]
        except Exception:  # noqa: BLE001
            return 0.0

        if not values:
            return 0.0

        mean_log_probability = sum(values) / len(values)
        return round(math.exp(mean_log_probability) * 100, 2)

    @staticmethod
    def text_score(text: str, confidence: float, label: str) -> float:
        compact = re.sub(r"\s+", "", text)
        length = len(compact)
        letters = sum(1 for char in compact if char.isalpha())
        digits = sum(1 for char in compact if char.isdigit())
        cyrillic = sum(
            1
            for char in compact
            if char.isalpha() and "CYRILLIC" in unicodedata.name(char, "")
        )
        symbols = max(length - letters - digits, 0)
        alpha_ratio = (letters / length) if length else 0.0
        cyrillic_ratio = (cyrillic / letters) if letters else 0.0

        score = confidence
        score += min(length, 18) * 5
        score += alpha_ratio * 18
        score += cyrillic_ratio * 24

        if 3 <= length <= 24:
            score += 12

        if label != "original":
            score += 3

        if length <= 1:
            score -= 25

        score -= symbols * 7

        return round(score, 2)
