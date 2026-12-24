"""Запуск сайта для настоящих пользователей: python serve.py

Используется waitress — надёжный сервер на чистом Python (работает и на Mac, и на Linux).
Он слушает только 127.0.0.1: снаружи к нему обращается Caddy, который даёт HTTPS (см. DEPLOY.md).

Важно: запускаем ОДИН процесс с несколькими потоками. Журнал с хэш-цепочкой
и кэш токена GigaChat рассчитаны на один процесс.
"""

import os

from waitress import serve

from server import app

HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))
THREADS = int(os.getenv("THREADS", "16"))  # сколько запросов обрабатывается одновременно
CONNECTIONS = int(os.getenv("CONNECTIONS", "500"))  # сколько браузеров может быть подключено сразу


def options():
    """Настройки waitress (их же проверяет test_load.py)."""
    return dict(host=HOST, port=PORT, threads=THREADS,
                connection_limit=CONNECTIONS,
                asyncore_use_poll=True,             # иначе при тысяче соединений сервер остановится
                channel_timeout=30,                 # обрывать «зависшие» соединения через 30 с
                max_request_body_size=4 * 1024 * 1024,  # до 4 МБ (фото); остальное ограничивает server.py
                ident=None)                         # не сообщать, какой сервер работает


def prepare():
    """Готовит базу до первых посетителей. Иначе несколько первых запросов сразу начали бы обновлять её вместе."""
    from db import connect
    with connect():
        pass
    import llm
    if llm.PARALLEL + llm.QUEUE >= THREADS:
        print(f"Внимание: бот может занять все потоки сервера. Поставьте в .env THREADS больше {llm.PARALLEL + llm.QUEUE}.")
    return llm.PARALLEL


if __name__ == "__main__":
    parallel = prepare()
    import backup
    import reminders
    if backup.start_background():
        print(f"Резервные копии: раз в сутки в {backup.BACKUP_DIR}")
    if reminders.start_background():
        print("Telegram: бот принимает подключения, напоминания о сроках включены")
    print(f"Сервер запущен: http://{HOST}:{PORT}  (потоков: {THREADS}, вопросов к GigaChat одновременно: {parallel})")
    serve(app, **options())
