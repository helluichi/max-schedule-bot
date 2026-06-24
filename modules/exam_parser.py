"""
Модуль парсинга экзаменационного расписания ИРНИТУ.
С удалением дубликатов.
"""

import requests
from bs4 import BeautifulSoup
from typing import List, Dict
import re
from datetime import datetime
import time
import random

from config import config
from modules.database import db_manager


class ExamParser:
    """Парсер экзаменационного расписания для сайта ИРНИТУ."""
    
    INSTITUTES = {
        50: "Байкальский институт БРИКС",
        69: "Институт Сибирская школа геонаук",
        33: "Институт авиамашиностроения и транспорта",
        45: "Институт архитектуры, строительства и дизайна",
        43: "Институт высоких технологий",
        15: "Институт заочно-вечернего обучения",
        46: "Институт информационных технологий и анализа данных",
        34: "Институт недропользования",
        36: "Институт экономики, управления и права",
        10: "Институт энергетики",
    }
    
    def __init__(self):
        self.base_url = "https://www.istu.edu/studentu/ucheba/studekzameny"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'ru-RU,ru;q=0.8,en-US;q=0.5,en;q=0.3',
            'Connection': 'keep-alive',
        })
    
    def fetch_page(self, url: str) -> str:
        try:
            response = self.session.get(url, timeout=60)
            response.raise_for_status()
            response.encoding = 'utf-8'
            return response.text
        except requests.RequestException as e:
            print(f"  ❌ Ошибка загрузки {url}: {e}")
            return ""
    
    def parse_exam_table(self, html: str, institute_name: str) -> List[Dict]:
        soup = BeautifulSoup(html, 'lxml')
        exams = []
        
        group_blocks = soup.find_all(['h4', 'h3'])
        
        for block in group_blocks:
            group_name = block.text.strip()
            if not re.search(r'[А-Я]{2,4}-', group_name):
                continue
            
            table = block.find_next('table')
            if not table:
                continue
            
            rows = table.select('tr')
            if len(rows) < 2:
                continue
            
            for row in rows[1:]:
                cols = row.select('td')
                if len(cols) < 3:
                    continue
                
                date_time = cols[0].text.strip()
                subject_teacher = cols[1].text.strip()
                classroom = cols[2].text.strip() if len(cols) > 2 else ""
                
                subject = subject_teacher
                teacher = ""
                if '\n' in subject_teacher:
                    parts = subject_teacher.split('\n')
                    subject = parts[0].strip()
                    teacher = '\n'.join(parts[1:]).strip()
                
                exam_date = ""
                exam_time = ""
                if date_time:
                    parts = date_time.split()
                    if len(parts) >= 2:
                        exam_date = parts[0]
                        exam_time = parts[1] if len(parts) > 1 else ""
                
                exams.append({
                    'group_name': group_name,
                    'subject': subject,
                    'teacher': teacher,
                    'exam_date': exam_date,
                    'time': exam_time,
                    'classroom': classroom,
                    'institute': institute_name,
                })
        
        return exams
    
    def get_all_exams(self) -> List[Dict]:
        all_exams = []
        
        print("=" * 60)
        print("Начинаем парсинг экзаменационного расписания")
        print("=" * 60)
        
        for inst_id, inst_name in self.INSTITUTES.items():
            url = f"{self.base_url}?subd_id={inst_id}"
            print(f"\n📚 Обработка: {inst_name} (ID: {inst_id})")
            
            html = self.fetch_page(url)
            if not html:
                print(f"  ⚠️ Не удалось загрузить страницу")
                continue
            
            exams = self.parse_exam_table(html, inst_name)
            if exams:
                all_exams.extend(exams)
                print(f"  ✅ Найдено экзаменов: {len(exams)}")
            else:
                print(f"  ⚠️ Экзамены не найдены")
            
            time.sleep(random.uniform(1, 3))
        
        print(f"\n📊 Всего найдено экзаменов: {len(all_exams)}")
        return all_exams
    
    def save_exams_to_db(self, exams: List[Dict]) -> int:
        """Сохраняет экзамены в базу данных, удаляя дубликаты."""
        if not exams:
            return 0
        
        # Удаляем дубликаты
        unique_exams = []
        seen = set()
        for exam in exams:
            # Создаем ключ для проверки дубликатов
            key = (
                exam.get('group_name', ''),
                exam.get('subject', ''),
                exam.get('exam_date', ''),
                exam.get('teacher', '')
            )
            if key not in seen:
                seen.add(key)
                unique_exams.append(exam)
        
        if len(unique_exams) < len(exams):
            print(f"  🗑️ Удалено дубликатов: {len(exams) - len(unique_exams)}")
        
        # Сохраняем уникальные экзамены
        db_manager.save_schedule_items([{
            "group_name": e.get('group_name', ''),
            "day_of_week": 0,
            "lesson_number": 0,
            "subject": f"📝 {e.get('subject', 'Экзамен')}",
            "teacher": e.get('teacher', ''),
            "classroom": f"{e.get('exam_date', '')} {e.get('time', '')} | {e.get('classroom', '')}",
            "lesson_type": "exam",
            "week_type": e.get('exam_date', '')
        } for e in unique_exams])
        
        return len(unique_exams)


def update_exam_schedule():
    print(f"\n🔄 Обновление экзаменационного расписания: {datetime.now()}")
    parser = ExamParser()
    exams = parser.get_all_exams()
    
    if exams:
        saved = parser.save_exams_to_db(exams)
        print(f"✅ Сохранено экзаменов: {saved}")
        return saved
    else:
        print("⚠️ Экзамены не найдены")
        return 0
