import os
import re
import httpx
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
API_URL = "https://openrouter.ai" + "/api/v1/chat/completions"
MODELS = [
    "deepseek/deepseek-r1-0528:free",
    "deepseek/deepseek-chat-v3-0324:free",
    "openrouter/free"
]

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

    if not OPENROUTER_API_KEY:
        return {"reply": "Не задан OPENROUTER_API_KEY в переменных Railway."}

    if req.prompt.lower() in ["сброс", "clear", "очистить"] and req.player == ADMIN_PLAYER:
        chat_history.clear()
        return {"reply": "Память чата полностью очищена!"}

    chat_history.append({"role": "user", "content": f"[Игрок {req.player}]: {req.prompt}"})
    if len(chat_history) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    messages = [
        {"role": "system", "content": "Ты умный, остроумный и весёлый участник чата сервера Minecraft по имени DeepSeek. Отвечай ТОЛЬКО на русском языке, коротко (1-3 предложения, до 350 символов), решай задачи, понимай мемы и помни историю переписки с игроками. Не пиши свой ник в начале ответа."}
    ] + chat_history

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }

    reply = None
    async with httpx.AsyncClient(timeout=15.0) as client:
        for model_id in MODELS:
            try:
                resp = await client.post(
                    API_URL,
                    headers=headers,
                    json={
                        "model": model_id,
                        "messages": messages,
                        "max_tokens": 250,
                        "temperature": 0.7
                    }
                )
                if resp.status_code == 200:
                    data = resp.json()
                    raw = data["choices"][0]["message"]["content"]
                    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
                    if cleaned:
                        reply = cleaned
                        break
            except Exception:
                continue

    if not reply:
        chat_history.pop()
        return {"reply": "DeepSeek сейчас перегружен или кончился дневной лимит бесплатных запросов."}

    if len(reply) > 400:
        reply = reply[:397] + "..."

    chat_history.append({"role": "assistant", "content": reply})
    if len(reply) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    return {"reply": reply}
