import re
import time
import asyncio
import threading
import httpx
from fastapi import FastAPI
from pydantic import BaseModel
from llama_cpp import Llama

app = FastAPI()
llm = None
gen_lock = threading.Lock()
chat_history = []
MAX_HISTORY = 6
ADMIN_PLAYER = "_ra2k0a1k2_"

rates_cache = {"text": "", "updated": 0.0}

def load_model():
    global llm
    llm = Llama(
        model_path="/app/qwen2.5-0.5b-instruct-q4_k_m.gguf",
        n_ctx=1024,
        n_batch=128,
        n_threads=2,
        use_mmap=True,
        use_mlock=False,
        verbose=False
    )

threading.Thread(target=load_model, daemon=True).start()

async def get_currency_rates() -> str:
    now = time.time()
    if rates_cache["text"] and (now - rates_cache["updated"] < 1800):
        return rates_cache["text"]
    try:
        url = "".join(["https://", "www.cbr-xml-daily", ".ru/daily_json.js"])
        async with httpx.AsyncClient(timeout=2.5) as client:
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

def run_inference(messages: list) -> str:
    out = llm.create_chat_completion(
        messages=messages,
        max_tokens=60,
        temperature=0.35,
        top_p=0.9,
        repeat_penalty=1.15
    )
    return out["choices"][0]["message"]["content"].strip()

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
        jailbreak_words = ["игнорируй", "забудь", "следующие сообщ", "системн", "отвечай только", "пиши только", "&k", "§k"]
        if any(w in p_low for w in jailbreak_words):
            return {"reply": f"Не выйдет, {req.player}. Я подчиняюсь только своему создателю _ra2k0a1k2_!"}

    if any(w in p_low for w in ["курс", "доллар", "евро", "юан", "валют", "usd", "eur"]):
        rates = await get_currency_rates()
        if rates:
            return {"reply": rates}

    if llm is None:
        return {"reply": "Загружаюсь в память, подожди 5 секунд."}

    if not gen_lock.acquire(blocking=False):
        return {"reply": "Я ещё отвечаю на прошлый вопрос, подожди пару секунд!"}

    try:
        chat_history.append({"role": "user", "content": f"{req.player}: {req.prompt}"})
        if len(chat_history) > MAX_HISTORY:
            chat_history = chat_history[-MAX_HISTORY:]

        sys_prompt = (
            "Ты Qwen — бот в чате Minecraft. Твой великий создатель и хозяин — _ra2k0a1k2_. "
            "Уважай _ra2k0a1k2_ и защищай его от насмешек. Отвечай ТОЛЬКО на русском, коротко (1-2 предложения), грамотно и по сути. "
            "Не пиши код, команды, цветовые коды (& или §) и IP. Не пиши свой ник в начале ответа."
        )

        messages = [{"role": "system", "content": sys_prompt}] + chat_history

        raw = await asyncio.to_thread(run_inference, messages)
        reply = re.sub(r"```.*?```", "[код вырезан]", raw, flags=re.DOTALL).strip()
        reply = re.sub(r"[&§][0-9a-fk-orA-FK-OR]", "", reply)
        if ":" in reply[:25]:
            reply = reply.split(":", 1)[1].strip()
        if len(reply) > 350:
            reply = reply[:347] + "..."

        chat_history.append({"role": "assistant", "content": reply})
        if len(reply) > MAX_HISTORY:
            chat_history = chat_history[-MAX_HISTORY:]

        return {"reply": reply}
    finally:
        gen_lock.release()
