"""
Модуль интеграции с базой данных PostgreSQL.
Использует SQLAlchemy.
"""

from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.sql import func
from typing import List, Dict

from config import config

Base = declarative_base()


class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    telegram_id = Column(String(100), unique=True, nullable=False)
    username = Column(String(100), nullable=True)
    first_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    group_name = Column(String(50), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())
    history = relationship("InteractionHistory", back_populates="user")

    def to_dict(self):
        return {
            "id": self.id,
            "telegram_id": self.telegram_id,
            "username": self.username,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "group_name": self.group_name
        }


class InteractionHistory(Base):
    __tablename__ = 'interaction_history'
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    user_message = Column(Text, nullable=False)
    bot_response = Column(Text, nullable=False)
    intent = Column(String(100), nullable=True)
    is_feedback_positive = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())
    user = relationship("User", back_populates="history")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "user_message": self.user_message,
            "bot_response": self.bot_response,
            "intent": self.intent,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class ScheduleItem(Base):
    __tablename__ = 'schedule'
    id = Column(Integer, primary_key=True)
    group_name = Column(String(50), nullable=False)
    day_of_week = Column(Integer, nullable=False)
    lesson_number = Column(Integer, nullable=False)
    subject = Column(String(200), nullable=False)
    teacher = Column(String(100), nullable=True)
    classroom = Column(String(50), nullable=True)
    lesson_type = Column(String(50), nullable=True)
    week_type = Column(String(20), nullable=True)
    updated_at = Column(DateTime, onupdate=func.now())

    def to_dict(self):
        return {
            "id": self.id,
            "group_name": self.group_name,
            "day_of_week": self.day_of_week,
            "lesson_number": self.lesson_number,
            "subject": self.subject,
            "teacher": self.teacher,
            "classroom": self.classroom,
            "lesson_type": self.lesson_type,
            "week_type": self.week_type
        }


class DatabaseManager:
    def __init__(self, db_url: str = None):
        self.db_url = db_url or config.DATABASE_URL
        self.engine = create_engine(self.db_url, echo=False)
        self.SessionLocal = sessionmaker(bind=self.engine)
        Base.metadata.create_all(self.engine)
    
    def get_session(self):
        return self.SessionLocal()
    
    def get_or_create_user(self, telegram_id: str, username: str = None,
                           first_name: str = None, last_name: str = None):
        session = self.get_session()
        try:
            user = session.query(User).filter_by(telegram_id=telegram_id).first()
            if not user:
                user = User(
                    telegram_id=telegram_id,
                    username=username,
                    first_name=first_name,
                    last_name=last_name
                )
                session.add(user)
                session.commit()
            return user
        finally:
            session.close()
    
    def update_user_group(self, telegram_id: str, group_name: str) -> bool:
        session = self.get_session()
        try:
            user = session.query(User).filter_by(telegram_id=telegram_id).first()
            if user:
                user.group_name = group_name
                session.commit()
                return True
            return False
        finally:
            session.close()
    
    def add_interaction(self, telegram_id: str, user_message: str,
                        bot_response: str, intent: str = None) -> bool:
        session = self.get_session()
        try:
            user = session.query(User).filter_by(telegram_id=telegram_id).first()
            if not user:
                user = User(telegram_id=telegram_id)
                session.add(user)
                session.flush()
            
            interaction = InteractionHistory(
                user_id=user.id,
                user_message=user_message,
                bot_response=bot_response,
                intent=intent
            )
            session.add(interaction)
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            print(f"Ошибка: {e}")
            return False
        finally:
            session.close()
    
    def clear_schedule(self) -> int:
        session = self.get_session()
        try:
            count = session.query(ScheduleItem).delete()
            session.commit()
            return count
        except Exception as e:
            session.rollback()
            print(f"Ошибка: {e}")
            return 0
        finally:
            session.close()
    
    def save_schedule_items(self, items: List[Dict]) -> int:
        session = self.get_session()
        try:
            saved = 0
            for item_data in items:
                if not all(k in item_data for k in ['group_name', 'day_of_week',
                                                     'lesson_number', 'subject']):
                    continue
                session.add(ScheduleItem(**item_data))
                saved += 1
            session.commit()
            return saved
        except Exception as e:
            session.rollback()
            print(f"Ошибка: {e}")
            return 0
        finally:
            session.close()
    
    def get_exams(self, group_name: str = None) -> List[Dict]:
        session = self.get_session()
        try:
            query = session.query(ScheduleItem).filter_by(lesson_type='exam')
            if group_name:
                query = query.filter_by(group_name=group_name)
            items = query.order_by(ScheduleItem.week_type).all()
            return [item.to_dict() for item in items]
        finally:
            session.close()
    
    def get_all_groups(self) -> List[str]:
        session = self.get_session()
        try:
            groups = session.query(ScheduleItem.group_name).filter(
                ScheduleItem.lesson_type == 'exam'
            ).distinct().all()
            return [g[0] for g in groups if g[0]]
        finally:
            session.close()
    
    def get_schedule(self, group_name: str = None, day_of_week: int = None,
                     teacher: str = None) -> List[Dict]:
        session = self.get_session()
        try:
            query = session.query(ScheduleItem).filter(ScheduleItem.lesson_type != 'exam')
            
            if group_name:
                query = query.filter_by(group_name=group_name)
            if day_of_week is not None:
                query = query.filter_by(day_of_week=day_of_week)
            if teacher:
                query = query.filter(ScheduleItem.teacher.contains(teacher))
            
            items = query.order_by(ScheduleItem.lesson_number).all()
            return [item.to_dict() for item in items]
        finally:
            session.close()


db_manager = DatabaseManager()
