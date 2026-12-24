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
THREADS = int(os.getenv("THREADS", "8"))  # сколько запросов обрабатывается одновременно

if __name__ == "__main__":
    import backup
    import reminders
    if backup.start_background():
        print(f"Резервные копии: раз в сутки в {backup.BACKUP_DIR}")
    if reminders.start_background():
        print("Telegram: бот принимает подключения, напоминания о сроках включены")
    print(f"Сервер запущен: http://{HOST}:{PORT}  (потоков: {THREADS})")
    serve(app, host=HOST, port=PORT, threads=THREADS,
          channel_timeout=30,                 # обрывать «зависшие» соединения через 30 с
          max_request_body_size=4 * 1024 * 1024,  # до 4 МБ (фото профиля); остальное сервер ограничивает 16 КБ
          ident=None)                         # не сообщать, какой сервер работает
