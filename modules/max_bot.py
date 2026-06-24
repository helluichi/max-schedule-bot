"""
Модуль интеграции с MAX.
Показывает ТОЛЬКО экзамены.
"""

import logging
from maxapi import Bot, Dispatcher
from maxapi.types import BotStarted, Command, MessageCreated

from config import config
from modules.database import db_manager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=config.TELEGRAM_TOKEN)
dp = Dispatcher()


def get_text_from_message(message) -> str:
    """Извлекает текст из сообщения MAX."""
    try:
        if hasattr(message, 'body') and hasattr(message.body, 'text'):
            return message.body.text
        elif hasattr(message, 'body') and hasattr(message.body, 'content'):
            return message.body.content
        elif hasattr(message, 'content'):
            return str(message.content)
        elif hasattr(message, 'text'):
            return message.text
        else:
            return str(message)
    except Exception as e:
        logger.error(f"Ошибка извлечения текста: {e}")
        return str(message)


def format_exams(exams, title: str) -> str:
    """Форматирует экзамены для вывода."""
    if not exams:
        return "Экзаменов нет."

    # Удаляем дубликаты прямо здесь
    unique_exams = []
    seen = set()
    for exam in exams:
        key = (
            exam.get('group_name', ''),
            exam.get('subject', ''),
            exam.get('week_type', ''),
            exam.get('teacher', '')
        )
        if key not in seen:
            seen.add(key)
            unique_exams.append(exam)

    text = f"📝 *Экзамены: {title}*\n\n"
    
    # Группируем по дате
    exams_by_date = {}
    for exam in unique_exams:
        date = exam.get('week_type', 'Дата не указана')
        if date not in exams_by_date:
            exams_by_date[date] = []
        exams_by_date[date].append(exam)
    
    for date in sorted(exams_by_date.keys()):
        text += f"📅 *{date}*\n"
        for exam in exams_by_date[date]:
            subject = exam['subject'].replace('📝 ', '')
            text += f"  📖 {subject}\n"
            if exam.get('teacher'):
                text += f"     👨‍🏫 {exam['teacher']}\n"
            if exam.get('classroom'):
                text += f"     🏛 {exam['classroom']}\n"
        text += "\n"

    return text


@dp.bot_started()
async def on_bot_started(event: BotStarted):
    user_id = str(event.user_id)
    db_manager.get_or_create_user(user_id)
    await event.bot.send_message(
        chat_id=event.chat_id,
        text="🎓 Привет! Я бот для экзаменов ИРНИТУ.\n\n"
             "📌 Команды:\n"
             "/exams - Показать экзамены\n"
             "/set_group - Выбрать группу\n"
             "/groups - Список групп\n"
             "/help - Помощь"
    )


@dp.message_created(Command('start'))
async def cmd_start(event: MessageCreated):
    user_id = str(event.message.sender.user_id)
    db_manager.get_or_create_user(user_id)
    await event.message.answer(
        "👋 Привет! Я бот для экзаменов ИРНИТУ.\n\n"
        "📌 Команды:\n"
        "/exams - Показать экзамены\n"
        "/set_group - Выбрать группу\n"
        "/groups - Список групп\n"
        "/help - Помощь"
    )


@dp.message_created(Command('help'))
async def cmd_help(event: MessageCreated):
    await event.message.answer(
        "📚 *Доступные команды:*\n\n"
        "/start - Начать диалог\n"
        "/help - Помощь\n"
        "/exams - Показать экзамены\n"
        "/set_group - Установить группу\n"
        "/groups - Список групп\n\n"
        "📌 *Как установить группу:*\n"
        "/set_group НАЗВАНИЕ ГРУППЫ"
    )


@dp.message_created(Command('groups'))
async def cmd_groups(event: MessageCreated):
    try:
        groups = db_manager.get_all_groups()
        if not groups:
            await event.message.answer("Список групп пока не загружен.")
            return
        
        text = "📋 *Доступные группы:*\n\n"
        for g in sorted(groups)[:30]:
            text += f"• {g}\n"
        
        if len(groups) > 30:
            text += f"\n... и еще {len(groups) - 30} групп"
        
        await event.message.answer(text)
    except Exception as e:
        logger.error(f"Ошибка cmd_groups: {e}")
        await event.message.answer("Произошла ошибка.")


@dp.message_created(Command('exams'))
async def cmd_exams(event: MessageCreated):
    try:
        user_id = str(event.message.sender.user_id)
        user = db_manager.get_or_create_user(user_id)

        if not user.group_name:
            await event.message.answer("Сначала установите группу: /set_group НАЗВАНИЕ")
            return

        exams = db_manager.get_exams(group_name=user.group_name)
        if not exams:
            await event.message.answer(f"Экзамены для группы {user.group_name} не найдены.")
            return

        await event.message.answer(format_exams(exams, user.group_name))
    except Exception as e:
        logger.error(f"Ошибка cmd_exams: {e}")
        await event.message.answer("Произошла ошибка.")


@dp.message_created(Command('set_group'))
async def cmd_set_group(event: MessageCreated):
    try:
        message_text = get_text_from_message(event.message)
        logger.info(f"Текст сообщения: {message_text}")
        
        if not message_text:
            await event.message.answer("Использование: /set_group НАЗВАНИЕ_ГРУППЫ\nНапример: /set_group ГГ-23-1")
            return
        
        parts = message_text.split()
        if len(parts) < 2:
            await event.message.answer("Использование: /set_group НАЗВАНИЕ_ГРУППЫ\nНапример: /set_group ИЭм-25-1")
            return

        group_name = parts[1].strip()
        user_id = str(event.message.sender.user_id)

        groups = db_manager.get_all_groups()
        logger.info(f"Всего групп: {len(groups)}")
        
        if not groups:
            await event.message.answer("Список групп пуст.")
            return
        
        # Проверяем точное совпадение
        if group_name in groups:
            db_manager.update_user_group(user_id, group_name)
            await event.message.answer(f"✅ Группа {group_name} установлена!")
            
            # Показываем экзамены (НО БЕЗ ДУБЛИКАТОВ)
            exams = db_manager.get_exams(group_name=group_name)
            if exams:
                await event.message.answer(format_exams(exams, group_name))
            return
        
        # Ищем частичное совпадение
        found = [g for g in groups if group_name.lower() in g.lower()]
        if found:
            db_manager.update_user_group(user_id, found[0])
            await event.message.answer(f"✅ Группа {found[0]} установлена!")
            
            exams = db_manager.get_exams(group_name=found[0])
            if exams:
                await event.message.answer(format_exams(exams, found[0]))
            return
        
        # Если не найдено, показываем похожие
        similar = [g for g in groups if g.startswith(group_name[:3])]
        if similar:
            text = f"Группа '{group_name}' не найдена.\n\nВозможно, вы имели в виду:\n"
            for g in similar[:5]:
                text += f"• {g}\n"
            await event.message.answer(text)
        else:
            await event.message.answer(f"Группа '{group_name}' не найдена. Используйте /groups для списка.")
            
    except Exception as e:
        logger.error(f"Ошибка cmd_set_group: {e}")
        await event.message.answer(f"Произошла ошибка: {str(e)}")


@dp.message_created()
async def handle_any_message(event: MessageCreated):
    try:
        message_text = get_text_from_message(event.message)
        
        if not message_text:
            return
            
        user_id = str(event.message.sender.user_id)
        text = message_text.lower()

        # Проверяем, спрашивают ли про экзамены
        exam_keywords = ['экзамен', 'зачет', 'сессия']
        if any(word in text for word in exam_keywords):
            user = db_manager.get_or_create_user(user_id)
            if user.group_name:
                exams = db_manager.get_exams(group_name=user.group_name)
                if exams:
                    await event.message.answer(format_exams(exams, user.group_name))
                    return
                else:
                    await event.message.answer(f"Экзамены для {user.group_name} не найдены.")
                    return
            else:
                await event.message.answer("Сначала установите группу: /set_group НАЗВАНИЕ")
                return

        await event.message.answer(
            "Я бот для экзаменов ИРНИТУ.\n"
            "Используйте /help для списка команд."
        )
            
    except Exception as e:
        logger.error(f"Ошибка handle_any_message: {e}")
        await event.message.answer(f"Произошла ошибка: {str(e)}")


async def run_bot_async():
    logger.info("Бот MAX запущен...")
    await dp.start_polling(bot)


def run_bot():
    import asyncio
    asyncio.run(run_bot_async())
