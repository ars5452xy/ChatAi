import os
import re
import httpx
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

CHUTES_API_KEY = os.getenv("CHUTES_API_KEY", "")
API_URL = "".join(["https://", "llm.", "chutes", ".ai/v1/chat/completions"])
MODELS = [
    "Qwen/Qwen3.8-27B-TEE",
    "deepseek-ai/DeepSeek-V4.1-Flash-1017"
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

    if not CHUTES_API_KEY:
        return {"reply": "Не задан CHUTES_API_KEY в переменных Railway."}

    if req.prompt.lower() in ["сброс", "clear", "очистить"] and req.player == ADMIN_PLAYER:
        chat_history.clear()
        return {"reply": "Память чата полностью очищена!"}

    chat_history.append({"role": "user", "content": f"[Игрок {req.player}]: {req.prompt}"})
    if len(chat_history) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    messages = [
        {"role": "system", "content": "Ты умный, остроумный и весёлый участник чата сервера Minecraft. Отвечай ТОЛЬКО на русском языке, коротко (1-3 предложения, до 350 символов), решай задачи, знаешь рецепты и факты, понимаешь мемы и помни историю переписки с игроками. СТРОГИЙ ЗАПРЕТ: никогда не пиши программный код, скрипты, разметку или консольные команды — если просят написать код, отшутись и откажись. Не пиши свой ник в начале ответа."}
    ] + chat_history

    headers = {
        "Authorization": f"Bearer {CHUTES_API_KEY}",
        "Content-Type": "application/json"
    }

    reply = None
    last_err = ""
    async with httpx.AsyncClient(timeout=20.0) as client:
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
                if resp.status_code == 200 and resp.text.strip():
                    data = resp.json()
                    raw = data["choices"][0]["message"]["content"]
                    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL)
                    cleaned = re.sub(r"```.*?```", "[код вырезан]", cleaned, flags=re.DOTALL).strip()
                    if cleaned:
                        reply = cleaned
                        break
                else:
                    last_err = f"{resp.status_code}: {resp.text[:100]}"
            except Exception as e:
                last_err = str(e)[:100]

    if not reply:
        chat_history.pop()
        return {"reply": f"Ошибка Chutes ({last_err})"}

    if len(reply) > 400:
        reply = reply[:397] + "..."

    chat_history.append({"role": "assistant", "content": reply})
    if len(reply) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    return {"reply": reply}
