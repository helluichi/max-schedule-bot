import requests
from typing import Dict

from config import config
from modules.database import db_manager

class YandexAssistant:
    def __init__(self):
        self.folder_id = config.YC_FOLDER_ID
        self.api_key = config.YC_API_KEY
        self.base_url = "https://llm.api.cloud.yandex.net/v2/inference"
        self.assistant_name = config.ASSISTANT_NAME
        self.knowledge_base = self._build_knowledge_base()
    
    def _build_knowledge_base(self) -> str:
        exams = db_manager.get_exams()
        if not exams:
            return "Экзамены не загружены."
        
        kb = []
        for exam in exams[:100]:  # Ограничиваем для контекста
            kb.append(f"{exam['group_name']}: {exam['subject']} ({exam.get('week_type', '')})")
        
        return "\n".join(kb)
    
    def update_knowledge_base(self):
        self.knowledge_base = self._build_knowledge_base()
        print("База знаний обновлена")
        return True
    
    def ask(self, user_query: str, user_id: str = None) -> Dict:
        system_prompt = f"""Ты - {self.assistant_name}, ассистент по экзаменам.
База знаний:
{self.knowledge_base}
Отвечай кратко и по делу."""
        
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Api-Key {self.api_key}", "Content-Type": "application/json"}
        payload = {"modelUri": f"gpt://{self.folder_id}/yandexgpt/latest",
                   "completionOptions": {"temperature": 0.3, "maxTokens": 500},
                   "messages": [{"role": "system", "text": system_prompt}, {"role": "user", "text": user_query}]}
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            if "result" in data and "alternatives" in data["result"]:
                answer = data["result"]["alternatives"][0]["message"]["text"]
                if user_id:
                    db_manager.add_interaction(user_id, user_query, answer)
                return {"success": True, "answer": answer}
            return {"success": False, "error": "Неверный формат ответа"}
        except Exception as e:
            return {"success": False, "error": str(e)}

def update_knowledge_base():
    return YandexAssistant().update_knowledge_base()
