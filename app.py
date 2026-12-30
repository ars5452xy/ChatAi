import os
import re
import httpx
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
API_URL = "".join(["https://", "models.", "github", ".ai/inference/chat/completions"])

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

    if not GITHUB_TOKEN:
        return {"reply": "Не задан GITHUB_TOKEN в переменных Railway."}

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
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        try:
            resp = await client.post(
                API_URL,
                headers=headers,
                json={
                    "model": "openai/gpt-4o-mini",
                    "messages": messages,
                    "max_tokens": 250,
                    "temperature": 0.7
                }
            )
            if resp.status_code != 200 or not resp.text.strip():
                chat_history.pop()
                err_text = resp.text[:120] if resp.text else f"пустой ответ ({resp.url})"
                return {"reply": f"Ошибка GitHub {resp.status_code}: {err_text}"}

            data = resp.json()
            raw = data["choices"][0]["message"]["content"]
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
