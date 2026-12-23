# Красивые номера — Telegram-игра

## Состав проекта

- `phone_game.html` — мини-приложение (веб-приложение Telegram). Вся игровая логика внутри.
- `bot.py` — Telegram-бот на aiogram 3, открывает приложение по кнопке «Играть».
- `requirements.txt` — зависимости.

## Быстрый запуск

1. Создай бота в @BotFather, получи токен.
2. Хости `phone_game.html` по HTTPS (GitHub Pages, Vercel, Netlify — бесплатно).
3. Впиши токен и адрес страницы в `bot.py` (переменные TOKEN и WEBAPP_URL).
4. `pip install -r requirements.txt` и `python bot.py`.
5. Напиши боту `/start` и жми «🎮 Играть».

## Локальный тест в браузере

Просто открой `phone_game.html` двойным кликом — игра работает и без Telegram.

## Структура сохранения (для будущего бэкенда)

Ключ `phoneGameSave` в localStorage:
`{ money, totalSpins, inventory[], earned, rare, epic, triplets, quests, name }`

## Дальнейшие шаги

- Перенести сохранение на сервер (SQLite + FastAPI).
- Добавить платежи (Telegram Stars) для докупки круток.
- Ограничить честность: генерацию и цены перенести на бэкенд, чтобы игрок не подкручивал вероятности.
