# ManualOCR

Локальное веб-приложение на Python для распознавания рукописных сканов через `TrOCR` и модель `cyrillic-trocr/trocr-handwritten-cyrillic`.

## Что делает проект

- принимает изображение через веб-интерфейс;
- запускает локальный OCR без внешнего API;
- показывает превью и распознанный текст;
- хранит документы и результаты в SQLite.

## Что в репозитории

В репозитории лежат только исходники и служебные файлы проекта:

- [app.py](/C:/GitHub/ManualOCR/app.py)
- [setup.bat](/C:/GitHub/ManualOCR/setup.bat)
- [start.bat](/C:/GitHub/ManualOCR/start.bat)
- [manualocr/](/C:/GitHub/ManualOCR/manualocr)
- [templates/](/C:/GitHub/ManualOCR/templates)
- [requirements.txt](/C:/GitHub/ManualOCR/requirements.txt)
- [.env.example](/C:/GitHub/ManualOCR/.env.example)

Вне репозитория обычно остаются:

- `.env`;
- виртуальное окружение `.venv`;
- кеш модели Hugging Face;
- локальная база `SQLite`;
- загруженные пользователем сканы.

Это нормально. Для GitHub не нужно коммитить ваши локальные пути или кеши.

Важно: OCR-воркер уже находится внутри проекта в [ocr_worker.py](/C:/GitHub/ManualOCR/manualocr/ocr_worker.py). Вне проекта может находиться только Python-интерпретатор, если вы сами захотите запускать приложение не через локальный `.venv`.

## Самый простой запуск на Windows

После клонирования проекта человеку достаточно:

```powershell
cd C:\GitHub\ManualOCR
.\setup.bat
.\start.bat
```

Что делают скрипты:

- [setup.bat](/C:/GitHub/ManualOCR/setup.bat) создаёт локальный `.venv`, ставит зависимости и копирует `.env.example` в `.env`, если его ещё нет;
- [start.bat](/C:/GitHub/ManualOCR/start.bat) запускает приложение через локальный `.venv`.

То есть теперь проект можно раздавать через GitHub заметно проще: человеку не нужно руками собирать команды по шагам, если у него уже установлен Python 3.11+.

## Как выкладывать на GitHub

1. Коммитьте код проекта, `.env.example`, `setup.bat`, `start.bat` и документацию.
2. Не коммитьте `.env`, `.venv`, `storage/manualocr.sqlite3`, `storage/uploads/*` и модельные кеши.
3. На новой машине пользователь клонирует репозиторий и запускает `setup.bat`, затем `start.bat`.

Пример публикации:

```powershell
cd C:\GitHub\ManualOCR
git add .
git commit -m "Initial ManualOCR release"
git branch -M main
git remote add origin https://github.com/USERNAME/REPO.git
git push -u origin main
```

## Ручная установка

Если не хотите использовать `setup.bat`, можно установить всё вручную.

1. Клонируйте репозиторий:

```powershell
git clone <YOUR_GITHUB_URL> C:\GitHub\ManualOCR
cd C:\GitHub\ManualOCR
```

2. Создайте виртуальное окружение:

```powershell
py -3 -m venv .venv
```

3. Установите зависимости:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

4. Создайте локальный `.env`:

```powershell
Copy-Item .env.example .env
```

5. Запустите приложение:

```powershell
.\.venv\Scripts\python.exe app.py
```

После запуска откройте [http://127.0.0.1:8000](http://127.0.0.1:8000).

## Настройка `.env`

Базовый вариант:

```env
APP_NAME="ManualOCR"
OCR_DEVICE="cpu"
OCR_CACHE_DIR="C:/Users/{user}/AppData/Local/ManualOCR/huggingface-cache"
```

Если приложение запускается тем же Python, что и OCR, `OCR_PYTHON_BINARY` можно не заполнять вообще.

Если нужен отдельный интерпретатор:

```env
OCR_PYTHON_BINARY="C:/Users/{user}/AppData/Local/ManualOCR/venv/Scripts/python.exe"
```

Полный пример лежит в [`.env.example`](/C:/GitHub/ManualOCR/.env.example).

Важно: пустые пути в `.env` теперь безопасны. Проект использует значения по умолчанию, а не пытается трактовать пустую строку как путь.

## Структура проекта

- [app.py](/C:/GitHub/ManualOCR/app.py) — точка входа Flask
- [__init__.py](/C:/GitHub/ManualOCR/manualocr/__init__.py) — создание приложения и маршруты
- [config.py](/C:/GitHub/ManualOCR/manualocr/config.py) — загрузка настроек из `.env`
- [database.py](/C:/GitHub/ManualOCR/manualocr/database.py) — работа с SQLite
- [ocr.py](/C:/GitHub/ManualOCR/manualocr/ocr.py) — запуск OCR и безопасный воркер
- [ocr_worker.py](/C:/GitHub/ManualOCR/manualocr/ocr_worker.py) — отдельный процесс для TrOCR
- [index.html](/C:/GitHub/ManualOCR/templates/index.html) — интерфейс

## Примечания

- первый запуск может быть долгим, потому что модель скачивается в локальный кеш;
- проект работает в безопасном режиме: отдельный OCR-процесс, таймаут и ограничение CPU-потоков;
- для лучшего качества используйте светлый скан без теней, где в кадре одно слово или одна строка;
- локальные данные по умолчанию можно хранить вне репозитория.
