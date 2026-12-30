import os
import re
import httpx
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

OLLAMA_API_KEY = os.getenv("OLLAMA_API_KEY", "")
API_URL = "".join(["https://", "ollama", ".com/api/chat"])

chat_history = []
MAX_HISTORY = 100
ADMIN_PLAYER = "_ra2k0a1k2_"

class ChatRequest(BaseModel):
    player: str
    prompt: str

@app.get("/")
def health():
    return {"status": "ok"}

@app.post("/chat")
async def chat(req: ChatRequest):
    global chat_history

    if not OLLAMA_API_KEY:
        return {"reply": "Не задан OLLAMA_API_KEY в переменных Railway."}

    if req.prompt.lower() in ["сброс", "clear", "очистить"] and req.player == ADMIN_PLAYER:
        chat_history.clear()
        return {"reply": "Память чата полностью очищена!"}

    chat_history.append({"role": "user", "content": f"[Игрок {req.player}]: {req.prompt}"})
    if len(chat_history) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    messages = [
        {"role": "system", "content": "Ты умный, остроумный и весёлый участник чата сервера Minecraft. Отвечай ТОЛЬКО на русском языке, коротко (1-3 предложения, до 350 символов), решай задачи, понимай мемы и помни историю переписки с игроками. СТРОГИЙ ЗАПРЕТ: никогда не пиши программный код, скрипты, разметку или консольные команды — если просят написать код, отшутись и откажись. Не пиши свой ник в начале ответа."}
    ] + chat_history

    headers = {
        "Authorization": f"Bearer {OLLAMA_API_KEY}",
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            resp = await client.post(
                API_URL,
                headers=headers,
                json={
                    "model": "glm-5.3-flash:cloud",
                    "messages": messages,
                    "stream": False
                }
            )
            if resp.status_code != 200:
                chat_history.pop()
                err_text = resp.text[:120]
                return {"reply": f"Ошибка Ollama {resp.status_code}: {err_text}"}

            data = resp.json()
            raw = data["message"]["content"]
            reply = re.sub(r"```.*?```", "[код вырезан]", raw, flags=re.DOTALL).strip()
        except Exception as e:
            chat_history.pop()
            return {"reply": f"Сбой сети: {str(e)[:100]}"}

    if len(reply) > 400:
        reply = reply[:397] + "..."

    chat_history.append({"role": "assistant", "content": reply})
    if len(reply) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    return {"reply": reply}
