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
gen_lock = asyncio.Lock()
last_turn = {"q": "", "a": ""}
ADMIN_PLAYER = "_ra2k0a1k2_"

rates_cache = {"text": "", "updated": 0.0}

def load_model():
    global llm
    llm = Llama(
        model_path="/app/qwen2.5-0.5b-instruct-q4_k_m.gguf",
        n_ctx=384,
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
                text = f"Официальный курс ЦБ РФ: 1 USD = {usd} ₽, 1 EUR = {eur} ₽, 1 CNY = {cny} ₽."
                rates_cache["text"] = text
                rates_cache["updated"] = now
                return text
    except Exception:
        pass
    return rates_cache["text"]

async def get_weather(city: str) -> str:
    try:
        clean_city = re.sub(r"[^\w\s\-]", "", city).strip()
        if not clean_city:
            clean_city = "Moscow"
        url = f"https://wttr.in{clean_city}?format=3&lang=ru"
        async with httpx.AsyncClient(timeout=1.2) as client:
            r = await client.get(url, headers={"User-Agent": "curl/7.68.0"})
            if r.status_code == 200 and r.text.strip():
                return f"Погода: {r.text.strip()}"
    except Exception:
        pass
    return ""

async def search_wiki(query: str) -> str:
    clean_q = re.sub(r"[^\w\s\-]", "", query).strip()
    for prefix in ["кто такой", "кто такая", "что такое", "загугли", "поиск", "инфо"]:
        clean_q = re.sub(rf"^{prefix}\s+", "", clean_q, flags=re.IGNORECASE).strip()
    if len(clean_q) < 3:
        return ""
    try:
        wiki_url = "".join(["https://", "ru.", "wikipedia", ".org/w/api.php"])
        params = {
            "action": "query",
            "list": "search",
            "srsearch": clean_q,
            "format": "json",
            "srlimit": 1
        }
        async with httpx.AsyncClient(timeout=0.9) as client:
            r = await client.get(wiki_url, params=params, headers={"User-Agent": "MinecraftBot/1.0"})
            if r.status_code == 200:
                hits = r.json().get("query", {}).get("search", [])
                if hits:
                    snippet = re.sub(r"<.*?>", "", hits[0].get("snippet", ""))
                    return f"Справка ({hits[0].get('title', '')}): {snippet}"[:180]
    except Exception:
        pass
    return ""

def run_inference(messages: list) -> str:
    out = llm.create_chat_completion(
        messages=messages,
        max_tokens=55,
        temperature=0.65,
        top_p=0.9,
        repeat_penalty=1.35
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
    global last_turn
    p_low = req.prompt.lower().strip()

    if p_low in ["сброс", "clear", "очистить"] and req.player == ADMIN_PLAYER:
        last_turn = {"q": "", "a": ""}
        return {"reply": f"Память очищена по приказу создателя {ADMIN_PLAYER}!"}

    if p_low in ["пр", "прив", "привет", "ку", "здарова", "дарова", "хай"]:
        if req.player == ADMIN_PLAYER:
            return {"reply": f"Здравия желаю, мой великий создатель {ADMIN_PLAYER}!"}
        return {"reply": f"Привет, {req.player}! Чего хотел?"}

    if len(p_low) <= 2 and p_low not in ["да", "не", "ок", "hi", "no", "ok"]:
        return {"reply": f"{req.player}, напиши нормальный вопрос, а не одну букву!"}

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
        return {"reply": f"Я Qwen, локальный ИИ-бот сервера, созданный великим {ADMIN_PLAYER}!"}

    if any(w in p_low for w in ["орел или решка", "орёл или решка", "подбрось монет", "кинь монет"]):
        side = random.choice(["Орёл!", "Решка!"])
        return {"reply": f"{req.player}, выпадает: {side}"}

    if any(w in p_low for w in ["шанс", "вероятност", "процент"]):
        pct = random.randint(0, 100)
        if pct >= 85:
            comment = "Готовься, это почти неизбежно!"
        elif pct >= 50:
            comment = "Шансы высокие, я бы напрягся."
        elif pct >= 20:
            comment = "Маловероятно, но расслабляться не стоит."
        else:
            comment = "Почти нереально, можешь спать спокойно."
        return {"reply": f"{req.player}, шанс этого — ровно {pct}%. {comment}"}

    if any(w in p_low for w in ["сколько весит", "сколько вешу", "какой вес"]):
        if req.player == ADMIN_PLAYER and any(w in p_low for w in ["я", "мой", "меня", ADMIN_PLAYER.lower()]):
            return {"reply": f"Вес великого {ADMIN_PLAYER} не измерить обычными весами — в нём слишком много гениальности!"}
        target = re.sub(r".*(сколько весит|сколько вешу|какой вес)\s*", "", p_low)
        target = re.sub(r"\bне\s+\d+.*", "", target).strip(" ?.!:,")
        if not target or target in ["я", "мой", "меня"]:
            target = req.player
        weight = random.randint(45, 140)
        return {"reply": f"{req.player}, по моим точным расчётам, {target} весит ровно {weight} кг!"}

    if any(w in p_low for w in ["курс", "доллар", "евро", "юан", "валют", "usd", "eur"]):
        rates = await get_currency_rates()
        if rates:
            return {"reply": rates}

    if p_low.startswith("погода"):
        city = re.sub(r"^погода\s*(в|во)?\s*", "", p_low).strip(" ?.!:,")
        w_text = await get_weather(city)
        if w_text:
            return {"reply": w_text}

    if llm is None:
        return {"reply": "Загружаюсь в память, подожди 5 секунд."}

    if gen_lock.locked():
        return {"reply": "Секунду, дописываю прошлый ответ..."}

    async with gen_lock:
        web_info = ""
        wiki_triggers = ["кто такой", "кто такая", "что такое", "загугли", "поиск ", "инфо "]
        if any(p_low.startswith(t) or f" {t}" in p_low for t in wiki_triggers):
            web_info = await search_wiki(req.prompt)

        short_prompt = req.prompt[:100].strip()
        sys_prompt = "Отвечай на том же языке, на котором задан вопрос (если по-русски — по-русски, если на другом языке — на нём), коротко (1-2 предложения), с юмором, не повторяя вопрос."
        if web_info:
            sys_prompt += f" {web_info}"
        elif last_turn["q"] and last_turn["a"]:
            sys_prompt += f" Прошлый вопрос: {last_turn['q']}. Твой прошлый ответ: {last_turn['a']}."

        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": short_prompt}
        ]

        raw = await asyncio.to_thread(run_inference, messages)

        reply = re.sub(r"[&§][0-9a-fk-orA-FK-OR]", "", raw).strip()
        reply = reply.replace("%", "")
        reply = re.sub(r"^_?[a-zA-Z0-9_]+:\s*", "", reply).strip()
        reply = reply.strip('"\'«»')

        if not reply:
            return {"reply": f"{req.player}, спроси ещё раз!"}

        if len(reply) > 350:
            reply = reply[:347] + "..."

        last_turn = {"q": short_prompt[:60], "a": reply[:60]}

        return {"reply": reply}
