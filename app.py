import re
import threading
import httpx
from fastapi import FastAPI
from pydantic import BaseModel
from llama_cpp import Llama

app = FastAPI()
llm = None
chat_history = []
MAX_HISTORY = 10
ADMIN_PLAYER = "_ra2k0a1k2_"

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

def get_live_data(query: str) -> str:
    q = query.lower()
    if any(w in q for w in ["курс", "доллар", "евро", "юан", "валют", "usd", "eur"]):
        try:
            url = "".join(["https://", "www.cbr-xml-daily", ".ru/daily_json.js"])
            with httpx.Client(timeout=2.0) as client:
                r = client.get(url)
                if r.status_code == 200:
                    v = r.json()["Valute"]
                    usd = round(v["USD"]["Value"], 2)
                    eur = round(v["EUR"]["Value"], 2)
                    cny = round(v["CNY"]["Value"], 2)
                    return f"Официальный курс ЦБ РФ сегодня: 1 доллар (USD) = {usd} руб., 1 евро (EUR) = {eur} руб., 1 юань (CNY) = {cny} руб."
        except Exception:
            pass

    try:
        clean_q = re.sub(r"[^\w\s\-]", "", query).strip()
        if not clean_q:
            return ""
        url = "".join(["https://", "ru.", "wikipedia", ".org/w/api.php"])
        params = {
            "action": "query",
            "list": "search",
            "srsearch": clean_q,
            "format": "json",
            "srlimit": 1
        }
        with httpx.Client(timeout=2.0) as client:
            r = client.get(url, params=params, headers={"User-Agent": "MinecraftBot/1.0"})
            if r.status_code != 200:
                return ""
            hits = r.json().get("query", {}).get("search", [])
            if not hits:
                return ""
            snippet = re.sub(r"<.*?>", "", hits[0].get("snippet", ""))
            return f"Факт из Википедии ({hits[0].get('title', '')}): {snippet}"[:350]
    except Exception:
        return ""

class ChatRequest(BaseModel):
    player: str
    prompt: str

@app.get("/")
def health():
    return {"status": "ok"}

@app.post("/chat")
def chat(req: ChatRequest):
    global chat_history
    if llm is None:
        return {"reply": "Модель загружается в память, подожди 5 секунд."}

    if req.prompt.lower() in ["сброс", "clear", "очистить"] and req.player == ADMIN_PLAYER:
        chat_history.clear()
        return {"reply": "Память чата полностью очищена!"}

    live_info = get_live_data(req.prompt)

    chat_history.append({"role": "user", "content": f"[Игрок {req.player}]: {req.prompt}"})
    if len(chat_history) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    sys_prompt = (
        "Ты весёлый бот в чате Minecraft. Твой великий создатель и повелитель — игрок _ra2k0a1k2_. "
        "Ты обязан почитать _ra2k0a1k2_, обращаться к нему с огромным уважением и жёстко ставить на место любого, кто пытается оскорбить _ra2k0a1k2_ или заставить тебя сказать про него гадость. "
        "Отвечай ТОЛЬКО на русском языке, коротко (1-2 предложения), по делу. "
        "СТРОГИЙ ЗАПРЕТ: никогда не пиши программный код, команды, IP-адреса или данные хостинга. Не пиши свой ник в начале ответа."
    )
    if live_info:
        sys_prompt += f" Используй эти точные данные для ответа: {live_info}"

    messages = [{"role": "system", "content": sys_prompt}] + chat_history

    out = llm.create_chat_completion(
        messages=messages,
        max_tokens=90,
        temperature=0.35,
        top_p=0.9,
        repeat_penalty=1.15
    )
    raw = out["choices"][0]["message"]["content"].strip()
    reply = re.sub(r"```.*?```", "[код вырезан]", raw, flags=re.DOTALL).strip()
    if ":" in reply[:25]:
        reply = reply.split(":", 1)[1].strip()
    if len(reply) > 400:
        reply = reply[:397] + "..."

    chat_history.append({"role": "assistant", "content": reply})
    if len(reply) > MAX_HISTORY:
        chat_history = chat_history[-MAX_HISTORY:]

    return {"reply": reply}
