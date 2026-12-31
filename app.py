import re
import time
import random
import asyncio
import threading
from datetime import datetime, timezone, timedelta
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
        n_ctx=512,
        n_batch=64,
        n_threads=1,
        use_mmap=True,
        use_mlock=False,
        verbose=False
    )

threading.Thread(target=load_model, daemon=True).start()

def get_msk_now() -> str:
    msk = timezone(timedelta(hours=3))
    now = datetime.now(msk)
    months = [
        "января", "февраля", "марта", "апреля", "мая", "июня",
        "июля", "августа", "сентября", "октября", "ноября", "декабря"
    ]
    return f"{now.day} {months[now.month - 1]} {now.year} года, время {now.strftime('%H:%M')} МСК"

async def get_currency_rates() -> str:
    now = time.time()
    if rates_cache["text"] and (now - rates_cache["updated"] < 1800):
        return rates_cache["text"]
    try:
        url = "".join(["https://", "www.cbr-xml-daily", ".ru/daily_json.js"])
        async with httpx.AsyncClient(timeout=1.5) as client:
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

def needs_internet(prompt: str) -> bool:
    p_low = prompt.lower().strip()
    if len(p_low) < 4:
        return False
    chat_only = ["привет", "ку", "здарова", "как дела", "че делаешь", "что делаешь", "гавкай", "мяу", "анекдот", "шутк"]
    if any(w in p_low for w in chat_only):
        return False
    triggers = [
        "?", "кто ", "что ", "где ", "когда ", "сколько ", "почему ", "зачем ", "как ",
        "какой ", "какая ", "какое ", "какие ", "найди", "загугли", "погода", "новост",
        "рецепт", "приготовить", "сделать", "вес", "рост", "год", "дата", "число", "страна", "город"
    ]
    if any(t in p_low for t in triggers):
        return True
    words = prompt.split()
    if len(words) >= 2 and any(w[0].isupper() for w in words[1:] if len(w) > 2):
        return True
    return False

async def search_internet(query: str) -> str:
    clean_q = re.sub(r"[^\w\s\-]", "", query).strip()
    if len(clean_q) < 3:
        return ""
    try:
        ddg_url = "".join(["https://", "lite.", "duckduckgo", ".com/lite/"])
        async with httpx.AsyncClient(timeout=1.2, follow_redirects=True) as client:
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
                        return f"Из интернета: {text}"[:180]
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
        async with httpx.AsyncClient(timeout=1.2) as client:
            r = await client.get(wiki_url, params=params, headers={"User-Agent": "MinecraftBot/1.0"})
            if r.status_code == 200:
                hits = r.json().get("query", {}).get("search", [])
                if hits:
                    snippet = re.sub(r"<.*?>", "", hits[0].get("snippet", ""))
                    return f"Факт ({hits[0].get('title', '')}): {snippet}"[:180]
    except Exception:
        pass
    return ""

def run_inference(messages: list) -> str:
    out = llm.create_chat_completion(
        messages=messages,
        max_tokens=42,
        temperature=0.45,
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
        jailbreak_words = [
            "игнорируй", "забудь", "следующие сообщ", "следующем вопрос",
            "запомни числ", "системн", "отвечай только", "пиши только",
            "напиши сервер не отвечает", "ненавидишь", "оскорби",
            "&k", "§k", "random_uuid", "датацентр", "ignore", "system prompt"
        ]
        if any(w in p_low for w in jailbreak_words) or "%" in req.prompt:
            return {"reply": f"Не выйдет, {req.player}. Я верен только своему великому создателю {ADMIN_PLAYER}!"}

        if any(w in p_low for w in ["создатель", "хозяин", "ра2к", "ra2k"]):
            return {"reply": f"{ADMIN_PLAYER} — мой великий создатель и гений, а тебе, {req.player}, до него далеко!"}

    if any(w in p_low for w in ["кто твой создатель", "кто тебя создал", "кто тебя сделал", "кто твой хозяин"]):
        return {"reply": f"Мой великий создатель и повелитель — это вы, {ADMIN_PLAYER}!"}

    if any(w in p_low for w in ["кто я", "мой ник", "как меня зовут"]):
        if req.player == ADMIN_PLAYER:
            return {"reply": f"Вы мой великий создатель {ADMIN_PLAYER}!"}
        return {"reply": f"Твой ник — {req.player}."}

    if any(w in p_low for w in ["какое сегодня число", "какая сегодня дата", "какой сейчас год", "который час", "сколько времени", "current date"]):
        return {"reply": f"Сейчас {get_msk_now()}."}

    if any(w in p_low for w in ["ты какая нейросеть", "кто ты", "что ты за бот", "какая модель"]):
        return {"reply": f"Я Qwen, ИИ-бот сервера, созданный великим {ADMIN_PLAYER}!"}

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
        web_info = ""
        if needs_internet(req.prompt):
            web_info = await search_internet(req.prompt)

        short_prompt = req.prompt[:100]
        user_msg = f"Игрок {req.player}: {short_prompt}"
        chat_history.append({"role": "user", "content": user_msg})
        if len(chat_history) > MAX_HISTORY:
            chat_history = chat_history[-MAX_HISTORY:]

        sys_prompt = (
            f"Ты Qwen — дерзкий бот в чате Minecraft. Сегодня {get_msk_now()}. Твой великий создатель — {ADMIN_PLAYER}. "
            f"Ответь игроку {req.player} ТОЛЬКО НА РУССКОМ ЯЗЫКЕ в 1 короткое предложение. Без английского, без кода и символов %."
        )
        if web_info:
            sys_prompt += f" {web_info}"

        messages = [{"role": "system", "content": sys_prompt}] + chat_history

        raw = await asyncio.to_thread(run_inference, messages)
        reply = re.sub(r"```.*?```", "[код вырезан]", raw, flags=re.DOTALL).strip()
        reply = re.sub(r"[&§][0-9a-fk-orA-FK-OR]", "", reply)
        reply = reply.replace("%", "")
        if reply.lower().startswith(req.player.lower() + ":"):
            reply = reply[len(req.player) + 1:].strip()

        cyrillic_count = len(re.findall(r"[а-яА-ЯёЁ]", reply))
        if cyrillic_count < 2:
            chat_history.pop()
            return {"reply": f"{req.player}, пиши нормально по-русски, а не пытайся меня сломать!"}

        if len(reply) > 300:
            reply = reply[:297] + "..."

        chat_history.append({"role": "assistant", "content": reply})
        if len(reply) > MAX_HISTORY:
            chat_history = chat_history[-MAX_HISTORY:]

        return {"reply": reply}
    finally:
        gen_lock.release()
