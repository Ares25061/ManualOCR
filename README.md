# ManualOCR Python

Python-only версия сервиса для распознавания рукописных сканов через `TrOCR` и модель `cyrillic-trocr/trocr-handwritten-cyrillic`.

## Что есть в проекте

- загрузка изображений через веб-интерфейс;
- локальное распознавание через Hugging Face `TrOCR`;
- хранение сканов, статуса обработки и текста в SQLite;
- превью скана, результат распознавания и история последних обработок;
- тот же пользовательский сценарий, что и в Laravel-версии, но полностью на Python.

## Почему проект легче организовать

- здесь нет `vendor`, `node_modules` и PHP-обвязки;
- модельный кеш по умолчанию можно хранить вне папки проекта;
- при желании виртуальное окружение тоже можно держать вне репозитория.

Важно: сама модель `TrOCR` и `torch` всё равно остаются самыми тяжёлыми частями, так что полный размер зависит в основном от Python-зависимостей и кеша Hugging Face, а не от фреймворка.

## Рекомендуемая установка

1. Создайте виртуальное окружение вне папки проекта, чтобы не раздувать репозиторий:

```powershell
C:\Users\Арсений\AppData\Local\Programs\Python\Python311\python.exe -m venv C:\Users\Арсений\AppData\Local\ManualOCRPython\venv
```

2. Установите зависимости:

```powershell
C:\Users\Арсений\AppData\Local\ManualOCRPython\venv\Scripts\python.exe -m pip install --upgrade pip
C:\Users\Арсений\AppData\Local\ManualOCRPython\venv\Scripts\python.exe -m pip install -r requirements.txt
```

3. Скопируйте `.env.example` в `.env` и при желании задайте путь кеша модели вне проекта:

```env
OCR_CACHE_DIR="C:/Users/Арсений/AppData/Local/ManualOCRPython/huggingface-cache"
```

## Запуск

```powershell
cd C:\GitHub\ManualOCRPython
C:\Users\Арсений\AppData\Local\ManualOCRPython\venv\Scripts\python.exe app.py
```

После запуска откройте:

- [http://127.0.0.1:8000](http://127.0.0.1:8000)

## Настройки

```env
APP_NAME="ManualOCR Python"
SECRET_KEY=
APP_DEBUG=false
APP_STORAGE_DIR=
APP_UPLOAD_DIR=
APP_DATABASE_PATH=
MAX_UPLOAD_MB=15
HISTORY_LIMIT=10

OCR_ENGINE_LABEL="TrOCR"
OCR_MODEL_NAME="cyrillic-trocr/trocr-handwritten-cyrillic"
OCR_DEFAULT_LABEL="cyrillic"
OCR_DEVICE="cpu"
OCR_PYTHON_BINARY="C:/Users/Арсений/AppData/Local/ManualOCRPython/venv/Scripts/python.exe"
OCR_CACHE_DIR=
OCR_MAX_NEW_TOKENS=48
OCR_NUM_BEAMS=1
OCR_CPU_THREADS=1
OCR_CPU_INTEROP_THREADS=1
OCR_TIMEOUT_SECONDS=90
OCR_MAX_IMAGE_DIMENSION=1800
OCR_ENABLE_PREPROCESS=true
```

## Структура

- `app.py` — точка входа
- `manualocr/config.py` — настройки и загрузка `.env`
- `manualocr/database.py` — работа с SQLite
- `manualocr/ocr.py` — локальный TrOCR и предобработка изображения
- `templates/index.html` — интерфейс

## Примечания

- первый запуск может быть долгим, потому что Hugging Face скачает веса модели в кеш;
- по умолчанию проект работает в безопасном режиме: без Flask debug, с одним beam, с одним CPU-потоком и с отдельным OCR-процессом с таймаутом;
- для лучшего качества используйте светлый скан без теней, где в кадре одно слово или одна строка;
- история и загруженные сканы хранятся в папке `storage`.
