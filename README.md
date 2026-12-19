# StudyFlow

Учебный планировщик задач. Поддерживает создание, редактирование и удаление задач, отметку выполнения, приоритеты, поиск и статистику. Данные хранятся в SQLite, действия записываются в журнал.

## Установка

Откройте терминал в папке этого проекта. Требуется Python 3.12.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Запуск

```powershell
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8041
```

Интерфейс: http://127.0.0.1:8041/

Документация API: http://127.0.0.1:8041/docs

Для остановки нажмите Ctrl+C. Файлы studyflow.db и studyflow.log создаются автоматически.

## Проверка

```powershell
.venv\Scripts\python -m pytest -q
```

Каталог app содержит модели БД, схемы проверки данных, операции с задачами и маршруты API. В app/static находится веб-интерфейс, в tests - тесты.
