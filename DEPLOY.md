# Запуск на сервере

Инструкция для сервера на Ubuntu 22.04/24.04. Всё делается в терминале сервера после подключения по SSH.

## 0. Что понадобится

- **Сервер (VPS) в России.** Платформой пользуются школьники, а по закону 152-ФЗ личные данные граждан РФ нужно хранить на серверах в России. Подойдут, например, Timeweb Cloud, Selectel, Yandex Cloud. Для начала хватит 1 ядра и 1–2 ГБ памяти.
- **Домен** (например, `vektor-uspeha.ru`), у которого A-запись указывает на IP сервера.
- Ключ GigaChat **для юрлица или ИП** (см. раздел «Перед запуском» в конце).

## 1. Подготовка сервера

```bash
sudo apt update && sudo apt install -y python3 python3-venv git sqlite3 ufw
sudo adduser --disabled-password --gecos "" vektor   # отдельный пользователь без прав администратора
sudo ufw allow OpenSSH && sudo ufw allow 80 && sudo ufw allow 443 && sudo ufw enable
```

Порт 8000 наружу **не открываем**: снаружи доступны только 80 и 443 (Caddy).

## 2. Код и зависимости

```bash
sudo -iu vektor
git clone https://github.com/imidget/OBI.git app && cd app
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# сертификат Минцифры для GigaChat (как на Mac)
curl -s "https://gu-st.ru/content/lending/russian_trusted_root_ca_pem.crt" >> $(python -m certifi)
```

## 3. Файл .env на сервере

```bash
cp .env.example .env && chmod 600 .env   # читать .env может только владелец
nano .env
```

Обязательно заполнить:

```
PRODUCTION=1
BEHIND_PROXY=1
FLASK_SECRET_KEY=...        # получить командой: python -c "import secrets; print(secrets.token_hex(32))"
OPERATOR_PASSWORD=...       # не короче 12 символов, не тот, что на ноутбуке
ADMIN_PASSWORD=...          # не короче 16 символов — пароль админки /admin
TEACHER_INVITE_CODE=...     # код для регистрации учителей (потом можно менять в /admin)
GIGACHAT_AUTH_KEY=...
```

Без `FLASK_SECRET_KEY` или с коротким паролем сервер в режиме `PRODUCTION=1` не запустится. Так и задумано.

Проверка: `python test_all.py` → все наборы ✅ (кроме, возможно, `run_tests.py`, если GigaChat ещё не настроен). Потом `exit`, чтобы вернуться к своему пользователю.

## 4. Автозапуск (systemd)

Файл `/etc/systemd/system/vektor.service`:

```ini
[Unit]
Description=Vektor uspeha site and support bot
After=network-online.target

[Service]
User=vektor
WorkingDirectory=/home/vektor/app
ExecStart=/home/vektor/app/.venv/bin/python serve.py
Restart=always
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now vektor
sudo systemctl status vektor        # должно быть active (running)
curl http://127.0.0.1:8000/health   # {"status":"ok"}
```

Логи сервера: `sudo journalctl -u vektor -f`.

## 5. HTTPS через Caddy

Caddy сам получает и продлевает бесплатный сертификат.

```bash
sudo apt install -y caddy
```

Файл `/etc/caddy/Caddyfile` (заменить домен на свой):

```
vektor-uspeha.ru {
    encode gzip
    reverse_proxy 127.0.0.1:8000
}
```

```bash
sudo systemctl reload caddy
```

Через минуту сайт открывается по `https://vektor-uspeha.ru`, а `http://` сам перенаправляется на `https://`.

## 6. Резервные копии (каждую ночь)

В `logs/` лежат база (аккаунты, ДЗ, баллы, переписка), журнал и фото профилей — их терять нельзя.

```bash
sudo -iu vektor
mkdir -p ~/backups
crontab -e
```

Добавить строку (копия каждую ночь в 3:17, хранятся 30 дней):

```
17 3 * * * cd ~/app && sqlite3 logs/vektor.db ".backup '$HOME/backups/vektor-$(date +\%F).db'" && cp logs/journal.jsonl ~/backups/journal-$(date +\%F).jsonl && tar czf ~/backups/photos-$(date +\%F).tgz -C logs photos 2>/dev/null; find ~/backups -mtime +30 -delete
```

Копии на том же сервере не спасут, если сломается сам сервер. Раз в неделю скачивай их к себе или включи у хостинга автоматические снимки диска.

## 7. Обновление сайта

```bash
sudo -iu vektor
cd ~/app && git pull && source .venv/bin/activate && pip install -r requirements.txt
python test_all.py && exit
sudo systemctl restart vektor
```

## Важно

- Запускается **один** процесс `serve.py` (с несколькими потоками). Не запускай несколько копий: журнал с хэш-цепочкой рассчитан на один процесс.
- `.env` и папка `logs/` никогда не попадают в Git.
- Пароль сотрудника меняется в `.env`, после этого `sudo systemctl restart vektor`.

## Перед запуском (не код, делаешь сама)

1. **GigaChat для бизнеса.** Ключ с `GIGACHAT_API_PERS` выдают физлицам для личного использования. Для сервиса нужен договор со Сбером от ИП или юрлица и scope `GIGACHAT_API_B2B` или `GIGACHAT_API_CORP`. Scope меняется в `.env`: строка `GIGACHAT_SCOPE`.
2. **Оператор персональных данных.** Перед сбором данных пользователей нужно подать уведомление в Роскомнадзор.
3. **Документы:** политика конфиденциальности, пользовательское соглашение, согласие на обработку данных. Для детей до 14 лет согласие даёт родитель. Эти документы лучше составить или проверить с юристом.
