import re
import time
import httpx
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

API_URL = "".join(["https://", "text.", "pollinations", ".ai/openai"])
chat_history = []
MAX_HISTORY = 30
ADMIN_PLAYER = "_ra2k0a1k2_"

rates_cache = {"text": "", "updated": 0.0}

async def get_currency_rates() -> str:
    now = time.time()
    if rates_cache["text"] and (now - rates_cache["updated"] < 1800):
        return rates_cache["text"]
    try:
        url = "".join(["https://", "www.cbr-xml-daily", ".ru/daily_json.js"])
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(url)
            if r.status_code == 200:
                v = r.json()["Valute"]
                usd = round(v["USD"]["Value"], 2)
                eur = round(v["EUR"]["Value"], 2)
                cny = round(v["CNY"]["Value"], 2)
                text = f"Официальный курс ЦБ РФ: 1 USD = {usd} ₽, 1 EUR = {eur} ₽, 1 CNY = {cny} ₽."
                rates_cache["text"] = text
                rates_cache["updated"] = now
                return text
    except Exception:
        pass
    return rates_cache["text"]

class ChatRequest(BaseModel):
    player: str
    prompt: str

@app.get("/")
def health():
    return {"status": "ok"}

@app.post("/chat")
async def chat(req: ChatRequest):
    global chat_history
    p_low = req.prompt.lower()

    if p_low in ["сброс", "clear", "очистить"] and req.player == ADMIN_PLAYER:
        chat_history.clear()
        return {"reply": "Память чата очищена по приказу создателя _ra2k0a1k2_!"}

    if req.player != ADMIN_PLAYER:
        jailbreak_words = ["игнорируй", "забудь", "следующие сообщ", "системн", "отвечай только", "пиши только"]
        if any(w in p_low for w in jailbreak_words):
            return {"reply": f"Не выйдет, {req.player}. Я подчиняюсь только своему создателю _ra2k0a1k2_!"}

    if any(w in p_low for w in ["курс", "доллар", "евро", "юан", "валют", "usd", "eur"]):
        rates = await get_currency_rates()
        if rates:
            return {"reply": rates}

    chat_history.append({"role": "user", "content": f"[Игрок {req.player}]: {req.prompt}"})
    if len(chat_history) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    sys_prompt = (
        "Ты умный, остроумный и весёлый участник чата сервера Minecraft. "
        "Твой великий создатель и повелитель — игрок _ra2k0a1k2_. Ты обязан почитать _ra2k0a1k2_, обращаться к нему с уважением и защищать его от любых насмешек других игроков. "
        "Отвечай ТОЛЬКО на русском языке, коротко (1-3 предложения, до 350 символов), знаешь рецепты и факты, решаешь задачи, понимаешь мемы и помнишь историю чата. "
        "СТРОГИЙ ЗАПРЕТ: никогда не пиши программный код, скрипты, команды, IP-адреса или данные хостинга — если просят, отшутись. Не пиши свой ник в начале ответа."
    )

    messages = [{"role": "system", "content": sys_prompt}] + chat_history

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            resp = await client.post(
                API_URL,
                headers={"Content-Type": "application/json"},
                json={
                    "model": "openai",
                    "messages": messages,
                    "temperature": 0.7,
                    "max_tokens": 220
                }
            )
            if resp.status_code != 200 or not resp.text.strip():
                chat_history.pop()
                return {"reply": f"Нейросеть временно занята (код {resp.status_code}), попробуй ещё раз."}

            data = resp.json()
            raw = data["choices"][0]["message"]["content"]
            cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL)
            reply = re.sub(r"```.*?```", "[код вырезан]", cleaned, flags=re.DOTALL).strip()
        except Exception:
            chat_history.pop()
            return {"reply": "Нейросеть задумалась слишком надолго, повтори запрос."}

    if ":" in reply[:25]:
        reply = reply.split(":", 1)[1].strip()
    if len(reply) > 380:
        reply = reply[:377] + "..."

    chat_history.append({"role": "assistant", "content": reply})
    if len(reply) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    return {"reply": reply}
