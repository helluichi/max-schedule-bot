import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    YC_FOLDER_ID = os.getenv("YC_FOLDER_ID")
    YC_API_KEY = os.getenv("YC_API_KEY")
    TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://max_bot_user:your_password_here@localhost:5432/max_schedule_bot")
    SCHEDULE_URL = os.getenv("SCHEDULE_URL", "https://www.istu.edu/studentu/ucheba/studekzameny")
    ASSISTANT_NAME = "MAX"
    SCHEDULE_UPDATE_INTERVAL = 6

config = Config()
