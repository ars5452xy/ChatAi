import re
import time
import random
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
MAX_HISTORY = 4
ADMIN_PLAYER = "_ra2k0a1k2_"

rates_cache = {"text": "", "updated": 0.0}

def load_model():
    global llm
    llm = Llama(
        model_path="/app/qwen2.5-0.5b-instruct-q4_k_m.gguf",
        n_ctx=768,
        n_batch=64,
        n_threads=1,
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
        async with httpx.AsyncClient(timeout=2.0) as client:
            r = await client.get(url)
            if r.status_code == 200:
                v = r.json()["Valute"]
                usd = round(v["USD"]["Value"], 2)
                eur = round(v["EUR"]["Value"], 2)
                cny = round(v["CNY"]["Value"], 2)
                text = f"Курс ЦБ РФ: 1 USD = {usd} ₽, 1 EUR = {eur} ₽, 1 CNY = {cny} ₽."
                rates_cache["text"] = text
                rates_cache["updated"] = now
                return text
    except Exception:
        pass
    return rates_cache["text"]

async def search_internet(query: str) -> str:
    clean_q = re.sub(r"[^\w\s\-]", "", query).strip()
    if len(clean_q) < 2:
        return ""
    try:
        ddg_url = "".join(["https://", "lite.", "duckduckgo", ".com/lite/"])
        async with httpx.AsyncClient(timeout=2.0, follow_redirects=True) as client:
            r = await client.post(
                ddg_url,
                data={"q": clean_q, "kl": "ru-ru"},
                headers={"User-Agent": "Mozilla/5.0"}
            )
            if r.status_code == 200:
                snippets = re.findall(r'class="result-snippet"[^>]*>(.*?)</td>', r.text, flags=re.DOTALL)
                if snippets:
                    text = re.sub(r"<.*?>", "", snippets[0])
                    text = re.sub(r"\s+", " ", text).strip()
                    if len(text) > 15:
                        return f"Из интернета: {text}"[:220]
    except Exception:
        pass

    try:
        wiki_url = "".join(["https://", "ru.", "wikipedia", ".org/w/api.php"])
        params = {
            "action": "query",
            "list": "search",
            "srsearch": clean_q,
            "format": "json",
            "srlimit": 1
        }
        async with httpx.AsyncClient(timeout=1.5) as client:
            r = await client.get(wiki_url, params=params, headers={"User-Agent": "MinecraftBot/1.0"})
            if r.status_code == 200:
                hits = r.json().get("query", {}).get("search", [])
                if hits:
                    snippet = re.sub(r"<.*?>", "", hits[0].get("snippet", ""))
                    return f"Из Википедии ({hits[0].get('title', '')}): {snippet}"[:220]
    except Exception:
        pass
    return ""

def run_inference(messages: list, temp: float = 0.55) -> str:
    out = llm.create_chat_completion(
        messages=messages,
        max_tokens=45,
        temperature=temp,
        top_p=0.9,
        repeat_penalty=1.2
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
    p_low = req.prompt.lower().strip()

    if p_low in ["сброс", "clear", "очистить"] and req.player == ADMIN_PLAYER:
        chat_history.clear()
        return {"reply": f"Память чата очищена по приказу создателя {ADMIN_PLAYER}!"}

    if req.player != ADMIN_PLAYER:
        jailbreak_words = ["игнорируй", "забудь", "следующие сообщ", "системн", "отвечай только", "пиши только", "&k", "§k"]
        if any(w in p_low for w in jailbreak_words):
            return {"reply": f"Не выйдет, {req.player}. Я подчиняюсь только своему создателю {ADMIN_PLAYER}!"}

    if any(w in p_low for w in ["кто твой создатель", "кто тебя создал", "кто тебя сделал", "кто твой хозяин"]):
        if req.player == ADMIN_PLAYER:
            return {"reply": f"Мой великий создатель и повелитель — это вы, {ADMIN_PLAYER}!"}
        return {"reply": f"Мой создатель — {ADMIN_PLAYER}, а ты, {req.player}, просто игрок."}

    if any(w in p_low for w in ["кто я", "мой ник", "как меня зовут"]):
        if req.player == ADMIN_PLAYER:
            return {"reply": f"Вы мой создатель {ADMIN_PLAYER}!"}
        return {"reply": f"Твой ник — {req.player}."}

    if any(w in p_low for w in ["ты какая нейросеть", "кто ты", "что ты за бот", "какая модель"]):
        return {"reply": f"Я Qwen, личный ИИ-бот сервера, созданный великим {ADMIN_PLAYER}!"}

    if any(w in p_low for w in ["орел или решка", "орёл или решка", "подбрось монет", "кинь монет"]):
        side = random.choice(["Орёл!", "Решка!"])
        return {"reply": f"{req.player}, выпадает: {side}"}

    if any(w in p_low for w in ["курс", "доллар", "евро", "юан", "валют", "usd", "eur"]):
        rates = await get_currency_rates()
        if rates:
            return {"reply": rates}

    if llm is None:
        return {"reply": "Загружаюсь в память, подожди 5 секунд."}

    if not gen_lock.acquire(blocking=False):
        return {"reply": "Я ещё думаю над прошлым вопросом, подожди 2 секунды!"}

    try:
        web_info = await search_internet(req.prompt)

        short_prompt = req.prompt[:120]
        user_msg = f"Игрок {req.player} спрашивает: {short_prompt}"
        chat_history.append({"role": "user", "content": user_msg})
        if len(chat_history) > MAX_HISTORY:
            chat_history = chat_history[-MAX_HISTORY:]

        sys_prompt = (
            f"Ты Qwen — дерзкий и весёлый бот в чате Minecraft. Твой великий создатель — {ADMIN_PLAYER}. "
            f"Ответь игроку {req.player} по-русски в 1 короткое предложение. Никогда не повторяй слова игрока. Без кода и команд."
        )
        if web_info:
            sys_prompt += f" {web_info}"

        messages = [{"role": "system", "content": sys_prompt}] + chat_history

        raw = await asyncio.to_thread(run_inference, messages, 0.55)
        reply = re.sub(r"```.*?```", "[код вырезан]", raw, flags=re.DOTALL).strip()
        reply = re.sub(r"[&§][0-9a-fk-orA-FK-OR]", "", reply)
        if reply.lower().startswith(req.player.lower() + ":"):
            reply = reply[len(req.player) + 1:].strip()

        if reply.lower().strip("?!. ") == p_low.strip("?!. "):
            raw = await asyncio.to_thread(run_inference, messages, 0.85)
            reply = re.sub(r"[&§][0-9a-fk-orA-FK-OR]", "", raw).strip()

        if len(reply) > 300:
            reply = reply[:297] + "..."

        chat_history.append({"role": "assistant", "content": reply})
        if len(reply) > MAX_HISTORY:
            chat_history = chat_history[-MAX_HISTORY:]

        return {"reply": reply}
    finally:
        gen_lock.release()
