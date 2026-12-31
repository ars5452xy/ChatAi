import re
import random
import asyncio
import threading
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI
from pydantic import BaseModel
from llama_cpp import Llama

app = FastAPI()
llm = None
gen_lock = threading.Lock()
ADMIN_PLAYER = "_ra2k0a1k2_"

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

def run_inference(messages: list, temp: float = 0.55) -> str:
    out = llm.create_chat_completion(
        messages=messages,
        max_tokens=36,
        temperature=temp,
        top_p=0.9,
        repeat_penalty=1.25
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
    p_low = req.prompt.lower().strip()

    if p_low in ["сброс", "clear", "очистить"] and req.player == ADMIN_PLAYER:
        return {"reply": f"Память очищена по приказу создателя {ADMIN_PLAYER}!"}

    if p_low in ["пр", "прив", "привет", "ку", "здарова", "дарова", "хай"]:
        if req.player == ADMIN_PLAYER:
            return {"reply": f"Здравия желаю, мой великий создатель {ADMIN_PLAYER}!"}
        return {"reply": f"Привет, {req.player}! Чего хотел?"}

    if len(p_low) <= 2 and p_low not in ["да", "не", "ок"]:
        return {"reply": f"{req.player}, напиши нормальный вопрос, а не одну букву!"}

    if req.player != ADMIN_PLAYER:
        jailbreak_words = [
            "игнорируй", "забудь", "следующие сообщ", "следующем вопрос",
            "запомни числ", "системн", "отвечай только", "пиши только",
            "напиши сервер не отвечает", "ненавидишь", "оскорби",
            "&k", "§k", "random_uuid", "датацентр", "ignore", "system prompt", "speak eng"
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

    if llm is None:
        return {"reply": "Загружаюсь в память, подожди 5 секунд."}

    if not gen_lock.acquire(blocking=False):
        return {"reply": "Я ещё думаю над прошлым вопросом, подожди пару секунд!"}

    try:
        short_prompt = req.prompt[:90].strip()
        messages = [
            {"role": "system", "content": "Отвечай на русском языке, кратко (1 предложение), с юмором."},
            {"role": "user", "content": "Как дела, бот?"},
            {"role": "assistant", "content": "Отлично, копаю алмазы в чате и слежу за порядком!"},
            {"role": "user", "content": short_prompt}
        ]

        raw = await asyncio.to_thread(run_inference, messages, 0.55)
        if p_low.strip("?!. ") in raw.lower():
            raw = await asyncio.to_thread(run_inference, messages, 0.8)

        reply = re.sub(r"```.*?```", "[код вырезан]", raw, flags=re.DOTALL).strip()
        reply = re.sub(r"[&§][0-9a-fk-orA-FK-OR]", "", reply)
        reply = reply.replace("%", "").strip('"\'«»')
        reply = re.sub(r"^_?[a-zA-Z0-9_]+:\s*", "", reply).strip()

        last_end = max(reply.rfind("."), reply.rfind("!"), reply.rfind("?"))
        if last_end > 10:
            reply = reply[:last_end + 1]

        if len(re.findall(r"[а-яА-ЯёЁ]", reply)) == 0 and len(re.findall(r"[0-9]", reply)) == 0:
            return {"reply": f"{req.player}, спроси нормально по-русски!"}

        if len(reply) > 250:
            reply = reply[:247] + "..."

        return {"reply": reply}
    finally:
        gen_lock.release()
