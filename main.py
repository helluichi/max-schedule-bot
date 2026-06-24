"""
Главный модуль проекта.
Теперь парсит ТОЛЬКО экзаменационное расписание.
"""

import sys
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler

from config import config
from modules.database import db_manager
from modules.exam_parser import update_exam_schedule
from modules.max_bot import run_bot


class ScheduleBot:
    
    def __init__(self):
        self.scheduler = BackgroundScheduler()
        self._setup_scheduler()
    
    def _setup_scheduler(self):
        # Обновление экзаменов каждые 6 часов
        self.scheduler.add_job(
            func=self.update_exams,
            trigger="interval",
            hours=config.SCHEDULE_UPDATE_INTERVAL,
            id="exam_update",
            next_run_time=datetime.now()
        )
        self.scheduler.start()
        print(f"🕒 Планировщик запущен. Обновление экзаменов каждые {config.SCHEDULE_UPDATE_INTERVAL} ч.")
    
    def update_exams(self):
        """Обновляет экзаменационное расписание."""
        try:
            print(f"🔄 Запуск обновления экзаменов в {datetime.now()}")
            result = update_exam_schedule()
            print(f"✅ Обновление завершено: сохранено {result} экзаменов")
        except Exception as e:
            print(f"❌ Ошибка при обновлении: {e}")
    
    def run(self):
        print("=" * 50)
        print("🎓 Чат-бот MAX (Экзамены ИРНИТУ) запускается...")
        print("=" * 50)
        
        # Проверяем, есть ли экзамены в БД
        exams = db_manager.get_exams()
        if not exams:
            print("⚠️ База данных пуста. Выполняется первичная загрузка экзаменов...")
            self.update_exams()
        else:
            print(f"✅ В базе уже есть {len(exams)} экзаменов")
        
        print("🤖 Запуск бота MAX...")
        run_bot()


def main():
    try:
        bot = ScheduleBot()
        bot.run()
    except KeyboardInterrupt:
        print("\n👋 Бот остановлен.")
        sys.exit(0)
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
