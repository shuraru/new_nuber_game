def menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎮 Играть",
                    web_app=WebAppInfo(url=WEBAPP_URL),
                )
            ]
        ]
    )


@dp.message(Command("start"))
async def cmd_start(message: Message):
    text = (
        "🎰 <b>Красивые номера телефонов</b>\n\n"
        "У тебя есть стартовый капитал — крути номера, "
        "выбивай редкие (триплеты, зеркала, ряды), "
        "коллекционируй и продавай!\n\n"
        "Нажми «Играть», чтобы начать 👇"
    )
    await message.answer(text, reply_markup=menu_keyboard(), parse_mode="HTML")


@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "💰 Крути номера — за крутку платишь.\n"
        "💎 Чем реже номер — тем дороже его можно продать.\n"
        "📦 Всё купленное лежит в инвентаре.\n"
        "🏆 Поднимайся в топе игроков!",
        reply_markup=menu_keyboard(),
    )


@dp.message()
async def any_message(message: Message):
    await message.answer("Нажми «Играть», чтобы открыть приложение 👇", reply_markup=menu_keyboard())


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
