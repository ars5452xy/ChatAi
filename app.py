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
chat_history = []
MAX_HISTORY = 4
ADMIN_PLAYER = "_ra2k0a1k2_"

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

def run_inference(messages: list, temp: float = 0.6) -> str:
    out = llm.create_chat_completion(
        messages=messages,
        max_tokens=45,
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
        short_prompt = req.prompt[:90]
        user_msg = f"Ответь коротко по-русски на вопрос игрока {req.player}: {short_prompt}"
        chat_history.append({"role": "user", "content": user_msg})
        if len(chat_history) > MAX_HISTORY:
            chat_history = chat_history[-MAX_HISTORY:]

        sys_prompt = (
            f"Ты бот Qwen в чате сервера. Твой единственный создатель — игрок {ADMIN_PLAYER}. Ты НЕ создатель Minecraft. "
            "Отвечай всегда на русском языке, кратко (1-2 предложения), по сути и с юмором."
        )

        messages = [{"role": "system", "content": sys_prompt}] + chat_history

        raw = await asyncio.to_thread(run_inference, messages, 0.6)
        reply = re.sub(r"```.*?```", "[код вырезан]", raw, flags=re.DOTALL).strip()
        reply = re.sub(r"[&§][0-9a-fk-orA-FK-OR]", "", reply)
        reply = reply.replace("%", "")
        if reply.lower().startswith(req.player.lower() + ":"):
            reply = reply[len(req.player) + 1:].strip()

        if len(re.findall(r"[а-яА-ЯёЁ]", reply)) == 0 and len(re.findall(r"[0-9]", reply)) == 0:
            chat_history.pop()
            return {"reply": f"{req.player}, спроси нормально по-русски!"}

        if len(reply) > 280:
            reply = reply[:277] + "..."

        last_assistant = next((m["content"] for m in reversed(chat_history) if m["role"] == "assistant"), "")
        if reply != last_assistant:
            chat_history.append({"role": "assistant", "content": reply})
            if len(reply) > MAX_HISTORY:
                chat_history = chat_history[-MAX_HISTORY:]

        return {"reply": reply}
    finally:
        gen_lock.release()
