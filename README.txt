КАК ЗАПУСТИТЬ
1. Залей на bot host: bot.py, requirements.txt, .env и папку static целиком.
2. В .env впиши BOT_TOKEN (токен от BotFather) и WEBAPP_URL.
   WEBAPP_URL — это адрес страницы игры, который выдаёт bot host для static/index.html,
   например: https://твой-проект.bothost.ru/static/index.html
3. Проверь адрес из WEBAPP_URL в обычном браузере — должна открыться игра.
4. Перезапусти контейнер на bot host и напиши боту /start.

ПРИМЕЧАНИЯ
- Прогресс Telegram-аккаунта хранится в браузере устройства (localStorage).
- Гостевой прогресс не сохраняется — это сделано намеренно.
